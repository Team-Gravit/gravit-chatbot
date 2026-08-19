"""tool use 루프 — Gemini generateContent 함수 호출(function calling).

contents는 Gemini REST 형식({"role", "parts": [...]}) 그대로 유지·직렬화되어
클라이언트와 왕복한다. 도구는 Toolset 단위(Notion/Jira)로 꽂아 넣는다.
"""

from collections.abc import Callable
from dataclasses import dataclass, field

from api import config
from api.core.gemini import GeminiClient, to_function_declarations


class ModelResponseError(Exception):
    """모델이 정상 종료(STOP/functionCall)하지 못한 경우."""

    def __init__(self, reason: str, detail: str = ""):
        self.reason = reason
        super().__init__(f"finishReason={reason} {detail}".strip())


class ToolError(Exception):
    """도구 실행 실패 — 메시지를 그대로 모델에 오류 결과로 돌려준다."""


@dataclass
class Toolset:
    """도구 정의 묶음과 실행기. run은 (name, input) -> 결과 텍스트, 실패 시 ToolError."""

    definitions: list[dict]
    run: Callable[[str, dict], str]
    names: set[str] = field(init=False)

    def __post_init__(self):
        self.names = {t["name"] for t in self.definitions}


def _run_tool(toolsets: list[Toolset], name: str, tool_input: dict) -> str:
    for ts in toolsets:
        if name in ts.names:
            return ts.run(name, tool_input)
    raise ToolError(f"알 수 없는 도구: {name}")


# usage 키는 웹 UI·CLI가 그대로 표시한다 (Gemini usageMetadata에서 매핑)
_EMPTY_USAGE = {"inputTokens": 0, "outputTokens": 0, "cacheReadInputTokens": 0}


def _accumulate_usage(usage: dict, response: dict) -> None:
    meta = response.get("usageMetadata", {})
    usage["inputTokens"] += meta.get("promptTokenCount") or 0
    # thinking 모델(2.5 계열)의 사고 토큰도 출력 과금이므로 합산
    usage["outputTokens"] += (meta.get("candidatesTokenCount") or 0) + (meta.get("thoughtsTokenCount") or 0)
    usage["cacheReadInputTokens"] += meta.get("cachedContentTokenCount") or 0


def ask(
    gemini: GeminiClient,
    toolsets: list[Toolset],
    contents: list[dict],
    on_log: Callable[[str], None],
    system: str,
) -> tuple[str, list[dict], dict]:
    """Gemini 형식 contents로 한 턴을 수행하고 (답변, 갱신된 히스토리, 토큰 usage 합계)를 반환한다."""
    declarations = to_function_declarations([t for ts in toolsets for t in ts.definitions])
    tool_calls = 0
    usage = dict(_EMPTY_USAGE)

    while True:
        response = gemini.generate(contents, system=system, function_declarations=declarations)
        _accumulate_usage(usage, response)

        candidates = response.get("candidates") or []
        if not candidates:
            reason = (response.get("promptFeedback") or {}).get("blockReason", "no_candidates")
            raise ModelResponseError(str(reason), "응답 후보가 없습니다 (입력 차단 가능)")

        candidate = candidates[0]
        parts = (candidate.get("content") or {}).get("parts") or []
        finish = candidate.get("finishReason", "")
        function_calls = [p["functionCall"] for p in parts if "functionCall" in p]

        if parts:
            contents.append({"role": "model", "parts": parts})

        if not function_calls:
            if finish == "MAX_TOKENS":
                raise ModelResponseError("MAX_TOKENS", f"maxOutputTokens={config.MAX_TOKENS} 초과로 응답이 잘렸습니다")
            if finish not in ("STOP", ""):
                raise ModelResponseError(finish)
            answer = "\n".join(p["text"] for p in parts if "text" in p).strip()
            if not answer:
                raise ModelResponseError(finish or "empty", "텍스트 응답이 비어 있습니다")
            return answer, contents, usage

        response_parts = []
        for call in function_calls:
            name, args = call.get("name", ""), dict(call.get("args") or {})
            tool_calls += 1
            if tool_calls > config.MAX_TOOL_CALLS:
                on_log(f"도구 호출 상한({config.MAX_TOOL_CALLS}회) 도달 — 지금까지의 정보로 답하도록 요청")
                payload = {"error": f"도구 호출 상한({config.MAX_TOOL_CALLS}회)에 도달했다. 지금까지 얻은 정보로 답하라."}
            else:
                on_log(f"{name}({args})")
                try:
                    payload = {"result": _run_tool(toolsets, name, args)}
                except ToolError as e:
                    payload = {"error": str(e)}
            response_parts.append({"functionResponse": {"name": name, "response": payload}})
        contents.append({"role": "user", "parts": response_parts})
