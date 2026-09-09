# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

`gravit-chatbot`(gravitchat)은 Gravit 서비스 팀의 내부 조회 챗봇이다. 팀 **Notion**(기획·회의록·문서)과
**Jira**(태스크·이슈)를 도구(function calling)로 실시간 검색·조회해 한국어로 답한다.
`organic-agent-ai/notionchat`이 아키텍처 원형이며, 차이는 두 가지다:
LLM이 Bedrock(Claude)이 아니라 **Gemini API**이고, **Jira 도구**가 추가됐다. AWS 의존성은 전혀 없다.

## 아키텍처

무상태 서버 — 대화 히스토리(Gemini `contents` 형식 JSON)는 클라이언트가 들고 매 요청에 왕복한다.
서버는 아무것도 저장하지 않으므로 Vercel 서버리스에 그대로 올라간다.

```
web/                      정적 프론트 (SSE 소비, history 왕복)
api/index.py              Vercel 진입점 (api.main:app re-export)
api/main.py               FastAPI — POST /api/chat (SSE), health
api/gravit_auth.py        Gravit 백오피스에 관리자 토큰을 되던져 검증 (introspection)
api/config.py             환경변수·상수의 단일 통로 (.env 지연 로드)
api/core/provider.py      run_turn(무상태 1턴) / ChatSession(CLI용) / Toolset 조립
api/core/agent.py         tool use 루프 (Gemini function calling, 호출 상한 8회)
api/core/gemini.py        Gemini REST 클라이언트 (httpx 직접 호출 — SDK 없음)
api/core/prompts.py       시스템 프롬프트 (+ workspace_map.md 삽입)
api/notion/               Notion API 클라이언트·블록→마크다운·도구 4종
api/jira/                 Jira Cloud v3 클라이언트·ADF→평문·도구 3종
```

핵심 결정:

- **Gemini는 SDK 없이 REST(httpx)로 호출한다.** `contents`가 그대로 JSON 직렬화 가능해
  무상태 히스토리 왕복과 궁합이 좋고 의존성이 최소화된다. 모델 교체는
  `GRAVITCHAT_MODEL_ID`만 바꾸면 된다 (기본 `gemini-2.5-flash`).
- 도구는 `Toolset` 단위로 조립한다 (`provider.toolsets()`). NOTION_TOKEN이 없으면 Notion 도구가,
  JIRA_* 가 없으면 Jira 도구가 빠진 채로 동작한다 — 부분 설정으로도 챗봇은 뜬다.
- 도구 정의는 `{name, description, input_schema}` 공통 형식으로 두고
  `gemini.to_function_declarations()`가 Gemini 형식으로 변환한다 (additionalProperties 제거).
- Jira 검색은 신형 `/rest/api/3/search/jql` 엔드포인트를 쓴다 (구 `/search`는 제거됨).
  본문·댓글은 ADF라서 `api/jira/adf.py`로 평문화한다.
- 시스템 프롬프트는 안정 프리픽스 — 날짜 등 가변 값은 넣지 않는다 (암시적 캐시 보호).
  오늘 날짜는 `run_turn`이 질문 앞에 `[오늘: ...]`로 주입한다 (KST).
- **인증은 Gravit 백오피스 관리자 토큰 introspection이다.** 호출자는 Gravit 관리자 페이지
  (gravit-admin-web의 Ravvit 화면)뿐이다. 클라이언트가 보낸 accessToken을 JWT로 파싱·검증하지 않고
  `GET {GRAVIT_API_HOST}/api/v1/admin/me`에 Bearer로 되던져 상태코드로만 판정한다 —
  서명 키를 공유하지 않고, 백오피스에서 계정을 정지시키면 챗봇 접근도 함께 끊긴다.
  성공만 메모리 캐시 300초(키 = `sha256(token)`), 실패는 캐시하지 않는다.

## 빌드 & 실행

```bash
python -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt
cp .env.example .env                      # 키 채우기 (GEMINI_API_KEY 필수)
python -m api                             # CLI 채팅
GRAVITCHAT_DEV_NO_AUTH=true uvicorn api.main:app --reload   # 웹 (http://localhost:8000)
pytest                                    # 테스트 (네트워크 없이 순수 함수·루프만)
```

`web/`의 채팅 UI는 관리자 토큰을 발급받을 수단이 없어 `GRAVITCHAT_DEV_NO_AUTH=true` 로컬 전용이다
(이 플래그는 Vercel 환경에서 무시된다). 실서비스 진입점은 gravit-admin-web의 Ravvit 화면이다.

배포는 Vercel: `vercel` CLI 또는 Git 연동. 환경변수는 Vercel 프로젝트 설정에 등록한다
(`GRAVIT_API_HOST` 필수). 커스텀 도메인·Route53은 쓰지 않는다.

## 작업 규칙

- 모델 ID·엔드포인트·상수는 `api/config.py`에만 둔다. 환경변수는 `config.env()`로만 읽는다.
- 인증 상태코드 매핑은 계약이다 — 401(만료·무효, 프론트가 재발급 후 1회 재시도) / 403(ADMIN 아님, 종착) /
  503(인증 서버 장애·판정 불가)을 뭉개지 마라. 특히 장애를 401로 내리면 프론트가 무의미한
  재발급·강제 로그아웃을 돈다. JWT 라이브러리·Gravit 시크릿은 이 레포에 들이지 않는다.
- 새 도구 추가: 해당 패키지 `tools.py`의 `TOOL_DEFINITIONS`에 정의 + `run_tool`에 분기.
  외부 API 오류는 클라이언트의 `*APIError`로 던지면 provider가 ToolError로 감싸
  모델에 오류 결과로 전달된다 (대화는 끊기지 않는다).
- 테스트는 네트워크 없이 — 외부 API는 페이크 객체로 대체한다 (tests/test_agent.py 참고).
- `api/core/workspace_map.md`를 채우면 모델이 검색 없이 주요 페이지 id를 바로 쓴다.
