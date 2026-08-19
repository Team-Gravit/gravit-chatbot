"""CLI 채팅 — gravit-chatbot/ 디렉토리에서 python -m api

필요 환경변수:
  GEMINI_API_KEY         Gemini API 키 (https://aistudio.google.com/apikey)
  NOTION_TOKEN           (선택) Notion Integration 토큰 — 설정 시 Notion 도구 활성화
  JIRA_BASE_URL 등       (선택) Jira 접속 정보 — 설정 시 Jira 도구 활성화
  GRAVITCHAT_MODEL_ID    (선택) 기본값은 config.py 참고. Gemini 모델 ID
"""

import readline  # noqa: F401 — input()에 라인 편집/히스토리 부여
import sys

from api import config
from api.core.provider import ChatError, ChatSession, enabled_tools


def main() -> None:
    session = ChatSession()

    print(f"gravitchat — 팀 Notion·Jira 조회 챗봇 (model: {config.model_id()}, tools: {', '.join(enabled_tools()) or '없음'})")
    print("질문을 입력하세요. 종료: exit / Ctrl-D\n")

    while True:
        try:
            question = input("you> ").strip()
        except (EOFError, KeyboardInterrupt):
            print()
            return
        if not question:
            continue
        if question.lower() in ("exit", "quit"):
            return

        try:
            answer = session.ask(question)
        except ChatError as e:
            print(f"[오류] {e}", file=sys.stderr)
            continue

        u = session.last_usage
        print(f"\n{answer}\n")
        if u:
            print(
                f"  📊 토큰 — 입력 {u['inputTokens']} · 출력 {u['outputTokens']}"
                f" · 캐시 읽기 {u['cacheReadInputTokens']}\n"
            )


if __name__ == "__main__":
    main()
