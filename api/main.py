"""FastAPI 챗봇 서버 — 무상태 규격 (Vercel 서버리스 배포 대응).

실행(로컬): gravit-chatbot/ 디렉토리에서 uvicorn api.main:app --reload
프론트엔드는 web/ 에 있고, 이 서버가 정적 파일로 서빙한다.

API 규격
--------
GET  /            채팅 웹 UI (web/index.html)
GET  /web/*       정적 자원 (style.css, app.js)
GET  /api/health  상태 확인(공개): {"status", "model", "tools", "auth"}
POST /api/chat    질문 1턴 수행. SSE(Server-Sent Events) 스트림 응답. 인증 필수.

  인증: Authorization: Bearer <Gravit 관리자 accessToken>
    401 토큰 만료·무효(재발급 후 재시도) / 403 ADMIN 아님(종착) / 503 인증 서버 장애.
    자세한 규약은 api/gravit_auth.py 참고.

  요청(JSON):
    {
      "question": "질문 텍스트",            # 필수
      "history": [ ... ]                    # 이전 턴에서 받은 history를 그대로 회신 (첫 턴은 [])
    }

  응답(SSE, text/event-stream) — 이벤트 순서:
    event: tool_log   data: {"message": "search_notion({...})"}    # 도구 호출마다 0회 이상
    event: answer     data: {"answer": "...", "history": [...]}    # 성공 종료 (1회)
    event: error      data: {"message": "..."}                     # 실패 종료 (1회)

  클라이언트 규약: answer 이벤트의 history를 저장했다가 다음 요청에 그대로 보낸다.
  history는 서버가 해석하는 불투명(opaque) 값이며 클라이언트가 내용을 수정하면 안 된다.
  대화 초기화 = history를 []로.
"""

import json
import queue
import threading
from pathlib import Path

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from api import config, gravit_auth
from api.core.provider import ChatError, enabled_tools, run_turn

app = FastAPI(title="gravitchat", version="0.1.0")

# web을 별도 도메인으로 배포하는 경우를 위한 CORS. 배포 시 GRAVITCHAT_CORS_ORIGINS에
# 프론트 주소를 지정한다 (쉼표 구분). 미설정이면 동일 출처 서빙만 가정하고 전체 허용.
# 인증은 Authorization 헤더로만 하므로 allow_credentials(쿠키)는 켜지 않는다.
app.add_middleware(
    CORSMiddleware,
    allow_origins=config.cors_origins(),
    allow_methods=["*"],
    allow_headers=["*"],
)

_WEB = Path(__file__).resolve().parent.parent / "web"


class ChatRequest(BaseModel):
    question: str = Field(min_length=1)
    history: list = Field(default_factory=list)


def bearer_token(request: Request) -> str:
    """Authorization: Bearer <token>에서 토큰만 꺼낸다. 헤더가 없거나 형식이 다르면 빈 문자열."""
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    return token.strip() if scheme.lower() == "bearer" else ""


def require_auth(request: Request) -> dict | None:
    """Gravit 백오피스에 토큰을 되던져 ADMIN인지 확인한다 (api/gravit_auth.py).

    상태코드를 그대로 전달하는 것이 계약이다 — 401(재발급 후 재시도)·403(종착)·
    503(인증 서버 장애)을 뭉개면 프론트가 무의미한 재발급 루프를 돈다.
    """
    if config.dev_no_auth():
        return None
    token = bearer_token(request)
    if not token:  # 헤더 없음·형식 불일치 → Gravit 호출 없이 거절
        raise HTTPException(status_code=401, detail="관리자 인증이 필요합니다")
    try:
        return gravit_auth.verify_admin(token)
    except gravit_auth.AuthError as e:
        raise HTTPException(status_code=e.status_code, detail=e.detail) from e


def _sse(event: str, data: dict) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n"


@app.get("/")
def index() -> FileResponse:
    return FileResponse(_WEB / "index.html")


@app.get("/api/health")
def health(request: Request) -> dict:
    """공개 엔드포인트 — 인증 없이 200. auth 필드로만 인증 상태를 알린다."""
    return {
        "status": "ok",
        "model": config.model_id(),
        "tools": enabled_tools(),
        "auth": _auth_state(request),
    }


def _auth_state(request: Request) -> str:
    """off = 무인증 모드, ok = 유효한 관리자 헤더 동봉, required = 헤더 없음·무효."""
    if config.dev_no_auth():
        return "off"
    token = bearer_token(request)
    if not token:
        return "required"
    try:
        gravit_auth.verify_admin(token)
    except gravit_auth.AuthError:  # 503(인증 서버 장애)도 여기선 "아직 통과 아님"
        return "required"
    return "ok"


@app.post("/api/chat")
def chat(req: ChatRequest, _admin: dict | None = Depends(require_auth)) -> StreamingResponse:
    def stream():
        events: queue.Queue = queue.Queue()
        terminal: dict = {}

        def on_log(message: str) -> None:
            events.put(("tool_log", {"message": message}))

        def worker() -> None:
            try:
                answer, history, usage = run_turn(req.question, req.history, on_log=on_log)
                terminal["event"] = ("answer", {"answer": answer, "history": history, "usage": usage})
            except ChatError as e:
                terminal["event"] = ("error", {"message": str(e)})
            except SystemExit as e:  # config의 필수 환경변수 누락 안내 (CLI 겸용이라 SystemExit)
                terminal["event"] = ("error", {"message": str(e)})
            except Exception as e:  # 마지막 방어선 — 스트림을 무한 대기로 두지 않는다
                terminal["event"] = ("error", {"message": f"서버 오류: {type(e).__name__}: {e}"})
            finally:
                events.put(None)

        thread = threading.Thread(target=worker, daemon=True)
        thread.start()
        while (item := events.get()) is not None:
            yield _sse(*item)
        thread.join()
        yield _sse(*terminal["event"])

    return StreamingResponse(
        stream(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


# 로컬 개발 편의용 동봉 서빙 — web을 별도 배포하면 이 마운트 없이 API만 동작한다
if _WEB.exists():
    app.mount("/web", StaticFiles(directory=_WEB), name="web")
