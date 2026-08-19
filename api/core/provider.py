"""대화 진입점 — 무상태 함수 run_turn과 로컬 UI용 ChatSession.

서버리스(FastAPI)는 히스토리를 요청으로 받아 run_turn에 넘기고,
로컬 CLI는 ChatSession이 히스토리를 대신 들고 같은 함수를 쓴다.
"""

import sys
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx

from api import config
from api.core.agent import ModelResponseError, Toolset, ToolError, ask
from api.core.gemini import GeminiAPIError, GeminiClient
from api.core.prompts import SYSTEM_PROMPT


class ChatError(Exception):
    """UI에 그대로 보여줄 수 있는 한국어 오류 메시지."""


def _default_log(message: str) -> None:
    print(f"  ⚙ {message}", file=sys.stderr, flush=True)


# 프로세스 수명 동안 재사용하는 클라이언트 (서버리스 웜 스타트에서도 유효)
_clients: dict = {}


def _gemini_client() -> GeminiClient:
    if "gemini" not in _clients:
        _clients["gemini"] = GeminiClient()
    return _clients["gemini"]


def _notion_toolset() -> Toolset:
    from api.notion import tools as notion_tools
    from api.notion.client import NotionAPIError, NotionClient

    client = NotionClient()

    def run(name: str, tool_input: dict) -> str:
        try:
            return notion_tools.run_tool(client, name, tool_input)
        except NotionAPIError as e:
            raise ToolError(f"Notion API 오류: {e}") from e

    return Toolset(definitions=notion_tools.TOOL_DEFINITIONS, run=run)


def _jira_toolset() -> Toolset:
    from api.jira import tools as jira_tools
    from api.jira.client import JiraAPIError, JiraClient

    client = JiraClient()

    def run(name: str, tool_input: dict) -> str:
        try:
            return jira_tools.run_tool(client, name, tool_input)
        except JiraAPIError as e:
            raise ToolError(f"Jira API 오류: {e}") from e

    return Toolset(definitions=jira_tools.TOOL_DEFINITIONS, run=run)


def toolsets() -> list[Toolset]:
    """설정된 백엔드만 도구로 노출한다 — 하나만 설정해도 챗봇은 동작한다."""
    if "toolsets" not in _clients:
        sets: list[Toolset] = []
        if config.notion_configured():
            sets.append(_notion_toolset())
        if config.jira_configured():
            sets.append(_jira_toolset())
        if not sets:
            raise ChatError(
                "연결된 도구가 없습니다. NOTION_TOKEN 또는 JIRA_BASE_URL/JIRA_EMAIL/JIRA_API_TOKEN을 설정하세요."
            )
        _clients["toolsets"] = sets
    return _clients["toolsets"]


def enabled_tools() -> list[str]:
    names = []
    if config.notion_configured():
        names.append("notion")
    if config.jira_configured():
        names.append("jira")
    return names


def _log_usage(usage: dict) -> None:
    """턴별 토큰 사용량을 서버 로그로 남긴다 (Vercel 함수 로그에서 비용 실측용)."""
    print(
        f"[usage] model={config.model_id()} in={usage['inputTokens']} out={usage['outputTokens']}"
        f" cache_read={usage['cacheReadInputTokens']}",
        flush=True,
    )


def run_turn(
    question: str,
    history: list,
    on_log=_default_log,
    today: str | None = None,  # 평가용 날짜 고정 (예: "2026-08-19(수)"). None이면 현재 KST
) -> tuple[str, list, dict]:
    """질문 1턴을 수행한다. history는 JSON 직렬화 가능한 Gemini contents 리스트.

    성공 시 (답변, 갱신된 history, 토큰 usage 합계)를 반환하고,
    실패 시 history를 질문 이전으로 되돌린 뒤 ChatError를 던진다.
    """
    sets = toolsets()
    checkpoint = len(history)
    # 오늘 날짜를 질문에 주입 — 시스템 프롬프트는 캐시 보호로 날짜를 못 넣으므로 여기서.
    # "다음 마감", "지난주 회의" 같은 시간 상대 질문의 기준점이 된다. (Vercel은 UTC라 KST 명시)
    if today is None:
        now = datetime.now(ZoneInfo("Asia/Seoul"))
        today = f"{now:%Y-%m-%d}({'월화수목금토일'[now.weekday()]})"
    history.append({"role": "user", "parts": [{"text": f"[오늘: {today}] {question}"}]})
    try:
        answer, history, usage = ask(_gemini_client(), sets, history, on_log=on_log, system=SYSTEM_PROMPT)
        _log_usage(usage)
        return answer, history, usage
    except ModelResponseError as e:
        del history[checkpoint:]
        raise ChatError(f"모델 응답 실패: {e}") from e
    except GeminiAPIError as e:
        del history[checkpoint:]
        raise ChatError(f"Gemini 오류: {e}") from e
    except httpx.HTTPError as e:
        del history[checkpoint:]
        raise ChatError(f"네트워크 오류: {e}") from e


class ChatSession:
    """히스토리를 들고 있는 로컬 CLI용 래퍼. 마지막 턴 usage는 last_usage로 노출."""

    def __init__(self):
        self.messages: list = []
        self.last_usage: dict = {}

    def reset(self) -> None:
        self.messages = []

    def ask(self, question: str, on_log=_default_log) -> str:
        answer, self.messages, self.last_usage = run_turn(question, self.messages, on_log=on_log)
        return answer
