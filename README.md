# Ravvit

Gravit 서비스 팀의 내부 조회 챗봇. 팀 **Notion**(기획·회의록·문서)과 **Jira**(태스크·이슈)를
function calling으로 실시간 검색·조회해 한국어로 답합니다. 기억에 의존해 팀 내부 사실을 지어내지 않고,
도구가 돌려준 문서·이슈의 출처 링크를 그대로 붙이는 것이 원칙입니다.

실서비스 진입점은 Gravit 관리자 페이지(gravit-admin-web)의 Ravvit 화면입니다.

> 조회 전용입니다. Notion·Jira의 쓰기 요청(생성·수정·삭제·댓글·상태 전환)은 네트워크에 닿기 전에 차단됩니다.

<br>

## 기술 스택

<img src="https://skillicons.dev/icons?i=python,fastapi,vercel,js&perline=6" alt="Python, FastAPI, Vercel, JavaScript" />

Google Gemini API (function calling) · httpx · Pydantic · Uvicorn · Notion API · Jira Cloud REST v3 · pytest

<br>

## 시작하기

```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env                    # GEMINI_API_KEY 필수

python -m api                           # CLI 채팅
GRAVITCHAT_DEV_NO_AUTH=true uvicorn api.main:app --reload   # 웹 UI (localhost:8000, 로컬 전용)

pytest                                  # 단위 테스트 (네트워크 불필요)
python -m tests.run_eval                # 골든셋 평가 (실제 Gemini·Notion·Jira 호출)
```

`NOTION_TOKEN`이 없으면 Notion 도구가, `JIRA_*`가 없으면 Jira 도구가 빠진 채로 뜹니다.
모델은 `GRAVITCHAT_MODEL_ID`만 바꾸면 교체됩니다.

<br>

## 구조

```
api/
├── index.py             Vercel 진입점 (api.main:app re-export)
├── main.py              FastAPI — POST /api/chat (SSE), GET /api/health
├── gravit_auth.py       관리자 토큰 introspection — 백오피스에 되던져 상태코드로만 판정
├── config.py            환경변수·상수의 단일 통로 (.env 지연 로드)
├── core/
│   ├── provider.py      run_turn(무상태 1턴) · ChatSession(CLI) · Toolset 조립
│   ├── agent.py         tool use 루프 (function calling, 호출 상한 8회)
│   ├── gemini.py        Gemini REST 클라이언트 (httpx 직접 호출 — SDK 없음)
│   └── prompts.py       시스템 프롬프트 (+ workspace_map.md 삽입)
├── notion/              클라이언트 · 블록→마크다운 · 도구 4종
└── jira/                클라이언트 · ADF→평문 · 도구 3종

web/                     정적 프론트 (SSE 소비, history 왕복)
tests/                   단위 테스트 + 골든셋 평가 러너(eval_questions.jsonl)
```

무상태 서버입니다. 대화 히스토리(Gemini `contents` 형식 JSON)는 클라이언트가 들고 매 요청에 왕복하며,
서버는 아무것도 저장하지 않으므로 Vercel 서버리스에 그대로 올라갑니다.

아키텍처, 작업 규칙은 [CLAUDE.md](CLAUDE.md) 참고.
