# gravitchat

Gravit 팀의 내부 조회 챗봇. 팀 **Notion**(기획·회의록·문서)과 **Jira**(태스크·이슈)를
Gemini function calling으로 실시간 검색·조회해 한국어로 답한다.

## 빠른 시작

```bash
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env        # GEMINI_API_KEY 필수, NOTION/JIRA는 설정한 쪽만 도구 활성화

python -m api                       # CLI 채팅
pytest                              # 테스트 (네트워크 불필요)

# 웹 UI → http://localhost:8000 (로컬 무인증 모드)
GRAVITCHAT_DEV_NO_AUTH=true uvicorn api.main:app --reload
```

## 키 발급

| 항목 | 발급처 |
|---|---|
| `GEMINI_API_KEY` | https://aistudio.google.com/apikey |
| `NOTION_TOKEN` | https://www.notion.so/my-integrations — 발급 후 조회할 페이지를 Integration에 **연결**해야 검색됨 |
| `JIRA_API_TOKEN` | https://id.atlassian.com/manage-profile/security/api-tokens (`JIRA_BASE_URL`=`https://<사이트>.atlassian.net`, `JIRA_EMAIL`=계정 이메일) |
| `GRAVIT_API_HOST` | 발급 없음 — Gravit 백오피스 주소만 적는다 (예: `https://api.gravit.co.kr`) |

## 인증

호출자는 Gravit 관리자 페이지(gravit-admin-web의 **Ravvit** 화면)뿐이다. 프론트가 로그인 때 받은
관리자 accessToken을 그대로 `Authorization: Bearer <token>`으로 실어 보내면, 챗봇은 그 토큰을
Gravit 백오피스에 되던져(`GET {GRAVIT_API_HOST}/api/v1/admin/me`) 상태코드로만 판정한다.
JWT를 직접 파싱하지 않으므로 서명 키를 이 레포와 공유하지 않고, 백오피스에서 계정을 정지시키면
챗봇 접근도 함께 끊긴다.

| Gravit 응답 | 챗봇 응답 | 프론트가 할 일 |
|---|---|---|
| `200` | 통과 | — |
| `401` | `401` | 토큰 재발급 후 1회 재시도 |
| `403` | `403` | ADMIN 아님 — 재시도해도 소용없는 종착 상태 |
| 타임아웃·연결 실패·그 외 | `503` | 인증 서버 장애 — 재발급·강제 로그아웃 금지, 잠시 후 재시도 |

`GET /api/health`는 인증 없이 200이며 `auth` 필드로 상태만 알린다
(`off` 무인증 모드 / `ok` 유효 헤더 동봉 / `required` 헤더 없음·무효).

`web/`의 채팅 UI는 관리자 토큰을 발급받을 수단이 없어 `GRAVITCHAT_DEV_NO_AUTH=true` 로컬 개발 전용이다.
이 플래그는 Vercel 환경에서 무시되므로 배포본은 항상 검증한다.

## 배포 (Vercel)

```bash
npm i -g vercel && vercel
```

환경변수는 Vercel 프로젝트 설정에 등록한다 — `GEMINI_API_KEY`와 함께 `GRAVIT_API_HOST`가 필수다
(미설정 시 모든 `/api/chat` 요청이 503). 프론트를 별도 도메인에 두면 `GRAVITCHAT_CORS_ORIGINS`에
그 출처를 지정해 좁힌다. 쿠키를 쓰지 않으므로 CORS credentials는 켜지 않는다.

아키텍처·작업 규칙은 [CLAUDE.md](CLAUDE.md) 참고.
