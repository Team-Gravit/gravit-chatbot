"""Gravit 관리자 토큰 검증 테스트 — httpx MockTransport로 네트워크 없이 상태코드 매핑을 검증한다.

계약(api/gravit_auth.py):
    200 → 통과 / 401 → 401 / 403 → 403 / 타임아웃·연결 실패 → 503 / 그 외 → 503
프론트가 이 코드에 따라 재발급·재시도·강제 로그아웃을 나누므로 뭉개면 안 된다.
"""

import httpx
import pytest
from fastapi.testclient import TestClient

from api import gravit_auth, main

HOST = "https://gravit.test"
TOKEN = "admin-access-token"
PROFILE = {"id": 7, "email": "ops@gravit.test", "role": "ADMIN"}


@pytest.fixture(autouse=True)
def _isolate(monkeypatch):
    """실제 .env·성공 캐시가 테스트에 새어들지 않게 한다."""
    monkeypatch.setenv("GRAVIT_API_HOST", HOST)
    monkeypatch.delenv("GRAVITCHAT_DEV_NO_AUTH", raising=False)
    monkeypatch.delenv("VERCEL", raising=False)
    gravit_auth.clear_cache()
    yield
    gravit_auth.clear_cache()


def _stub(monkeypatch, handler) -> list[httpx.Request]:
    """gravit_auth의 httpx 클라이언트를 MockTransport로 갈아끼우고, 오간 요청을 기록한다."""
    seen: list[httpx.Request] = []

    def record(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return handler(request)

    monkeypatch.setattr(
        gravit_auth,
        "_http",
        httpx.Client(timeout=1.0, transport=httpx.MockTransport(record)),
    )
    return seen


def _responder(status: int, body: dict | None = None):
    return lambda request: httpx.Response(status, json=body if body is not None else {})


def _raiser(exc: Exception):
    def handler(request: httpx.Request):
        raise exc

    return handler


# --- 매핑 표 5행 ---

def test_200_통과하고_운영자_프로필을_돌려준다(monkeypatch):
    seen = _stub(monkeypatch, _responder(200, PROFILE))

    assert gravit_auth.verify_admin(TOKEN) == PROFILE

    assert str(seen[0].url) == f"{HOST}/api/v1/admin/me"
    assert seen[0].headers["Authorization"] == f"Bearer {TOKEN}"


def test_401은_401로_전달한다(monkeypatch):
    _stub(monkeypatch, _responder(401))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin(TOKEN)
    assert e.value.status_code == 401


def test_403은_403으로_전달한다(monkeypatch):
    """토큰은 유효하나 ADMIN이 아닌 종착 상태 — 401로 낮추면 프론트가 재발급을 돈다."""
    _stub(monkeypatch, _responder(403))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin(TOKEN)
    assert e.value.status_code == 403


@pytest.mark.parametrize(
    "exc",
    [
        httpx.ConnectTimeout("timed out"),
        httpx.ReadTimeout("timed out"),
        httpx.ConnectError("connection refused"),
    ],
)
def test_타임아웃_연결실패는_503(monkeypatch, exc):
    _stub(monkeypatch, _raiser(exc))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin(TOKEN)
    assert e.value.status_code == 503


@pytest.mark.parametrize("status", [400, 404, 429, 500, 502])
def test_그_외_응답은_503_판정불가는_거절(monkeypatch, status):
    _stub(monkeypatch, _responder(status))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin(TOKEN)
    assert e.value.status_code == 503


# --- 토큰 없음·캐시 ---

def test_빈_토큰은_gravit_호출_없이_401(monkeypatch):
    seen = _stub(monkeypatch, _responder(200, PROFILE))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin("")
    assert e.value.status_code == 401
    assert seen == []


def test_GRAVIT_API_HOST_미설정은_503(monkeypatch):
    """필수 환경변수 누락도 판정 불가 — SystemExit이 요청 처리로 새어나가지 않는다."""
    monkeypatch.delenv("GRAVIT_API_HOST", raising=False)
    monkeypatch.setattr("api.config._dotenv_loaded", True)  # .env가 값을 채우지 않게
    _stub(monkeypatch, _responder(200, PROFILE))

    with pytest.raises(gravit_auth.AuthError) as e:
        gravit_auth.verify_admin(TOKEN)
    assert e.value.status_code == 503


def test_성공은_캐시하고_원문_토큰은_남기지_않는다(monkeypatch):
    seen = _stub(monkeypatch, _responder(200, PROFILE))

    assert gravit_auth.verify_admin(TOKEN) == PROFILE
    assert gravit_auth.verify_admin(TOKEN) == PROFILE

    assert len(seen) == 1  # 두 번째는 캐시 적중
    assert all(TOKEN not in key for key in gravit_auth._cache)


def test_실패는_캐시하지_않는다(monkeypatch):
    """정지된 계정이 캐시에 눌러앉지 않게 — 실패는 매번 다시 물어본다."""
    seen = _stub(monkeypatch, _responder(401))

    for _ in range(2):
        with pytest.raises(gravit_auth.AuthError):
            gravit_auth.verify_admin(TOKEN)
    assert len(seen) == 2


def test_캐시는_TTL이_지나면_다시_묻는다(monkeypatch):
    seen = _stub(monkeypatch, _responder(200, PROFILE))
    gravit_auth.verify_admin(TOKEN)

    now = __import__("time").time() + gravit_auth._CACHE_TTL + 1
    monkeypatch.setattr(gravit_auth.time, "time", lambda: now)
    gravit_auth.verify_admin(TOKEN)

    assert len(seen) == 2


# --- 엔드포인트 계약 (api/main.py) ---

@pytest.fixture
def client() -> TestClient:
    return TestClient(main.app)


def test_health는_무인증_200(client):
    res = client.get("/api/health")

    assert res.status_code == 200
    assert res.json()["auth"] == "required"  # 헤더 없음


def test_health_auth_필드(client, monkeypatch):
    _stub(monkeypatch, _responder(200, PROFILE))
    assert client.get("/api/health", headers={"Authorization": f"Bearer {TOKEN}"}).json()["auth"] == "ok"

    _stub(monkeypatch, _responder(401))
    assert client.get("/api/health", headers={"Authorization": "Bearer bad"}).json()["auth"] == "required"

    monkeypatch.setenv("GRAVITCHAT_DEV_NO_AUTH", "true")
    assert client.get("/api/health").json()["auth"] == "off"


@pytest.mark.parametrize(
    "headers",
    [{}, {"Authorization": "Basic abc"}, {"Authorization": TOKEN}, {"Authorization": "Bearer "}],
)
def test_chat은_헤더_없거나_형식이_다르면_gravit_호출_없이_401(client, monkeypatch, headers):
    seen = _stub(monkeypatch, _responder(200, PROFILE))

    res = client.post("/api/chat", json={"question": "안녕"}, headers=headers)

    assert res.status_code == 401
    assert seen == []


@pytest.mark.parametrize("upstream,expected", [(401, 401), (403, 403), (500, 503)])
def test_chat은_gravit_상태코드를_그대로_전달한다(client, monkeypatch, upstream, expected):
    _stub(monkeypatch, _responder(upstream))

    res = client.post(
        "/api/chat", json={"question": "안녕"}, headers={"Authorization": f"Bearer {TOKEN}"}
    )

    assert res.status_code == expected


def test_chat은_인증_서버_장애를_401이_아닌_503으로(client, monkeypatch):
    """401로 뭉개면 프론트가 무의미한 재발급·강제 로그아웃을 돈다."""
    _stub(monkeypatch, _raiser(httpx.ConnectTimeout("timed out")))

    res = client.post(
        "/api/chat", json={"question": "안녕"}, headers={"Authorization": f"Bearer {TOKEN}"}
    )

    assert res.status_code == 503


def test_dev_no_auth는_Vercel에서_무시된다(client, monkeypatch):
    """배포본에 플래그가 실수로 켜져도 검증을 건너뛰지 않는다."""
    monkeypatch.setenv("GRAVITCHAT_DEV_NO_AUTH", "true")
    monkeypatch.setenv("VERCEL", "1")

    assert client.post("/api/chat", json={"question": "안녕"}).status_code == 401
