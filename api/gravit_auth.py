"""Gravit 백오피스 관리자 토큰 검증 — introspection 방식.

챗봇은 JWT를 직접 파싱·검증하지 않는다. 클라이언트가 보낸 accessToken을 그대로
Gravit 백오피스의 ADMIN 전용 엔드포인트에 되던지고 상태코드로만 판정한다.
서명 키를 이 레포와 공유할 필요가 없고, 백오피스에서 계정을 정지시키면
(캐시 TTL 이내로) 챗봇 접근도 함께 끊긴다.

    GET {GRAVIT_API_HOST}/api/v1/admin/me
    Authorization: Bearer <accessToken>

상태코드 매핑 — 프론트 동작이 여기 의존한다:
    200  통과 (본문 = 운영자 프로필)
    401  토큰 만료·무효 → 프론트가 reissue 후 1회 재시도
    403  토큰은 유효하나 ADMIN 아님 → 재시도해도 소용없는 종착 상태
    503  타임아웃·연결 실패·그 외 응답 = 판정 불가. 401로 뭉개면
         프론트가 무의미한 재발급·강제 로그아웃을 돈다.
"""

import hashlib
import time

import httpx

from api import config

ADMIN_ME_PATH = "/api/v1/admin/me"

_TIMEOUT = 5.0
_CACHE_TTL = 300  # 성공 판정만 캐시 (초)

# 캐시 키는 sha256(token) — 원문 토큰은 어떤 자료구조에도 남기지 않는다.
_cache: dict[str, tuple[float, dict]] = {}

_http: httpx.Client | None = None


class AuthError(Exception):
    """검증 실패. status_code를 그대로 클라이언트에 돌려주기 위한 예외."""

    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


def _client() -> httpx.Client:
    """프로세스 수명 동안 재사용 — 서버리스 웜 인스턴스에서 TLS 핸드셰이크를 아낀다."""
    global _http
    if _http is None:
        _http = httpx.Client(timeout=_TIMEOUT)
    return _http


def _key(token: str) -> str:
    return hashlib.sha256(token.encode()).hexdigest()


def _cached(key: str) -> dict | None:
    now = time.time()
    for stale in [k for k, (expires, _) in _cache.items() if expires <= now]:
        _cache.pop(stale, None)
    entry = _cache.get(key)
    return entry[1] if entry else None


def clear_cache() -> None:
    _cache.clear()


def verify_admin(token: str) -> dict:
    """유효한 ADMIN 토큰이면 운영자 프로필을 반환, 아니면 AuthError를 던진다."""
    if not token:
        raise AuthError(401, "관리자 인증이 필요합니다")

    key = _key(token)
    if (profile := _cached(key)) is not None:
        return profile

    try:
        host = config.gravit_api_host()
    except SystemExit as e:  # 필수 환경변수 누락 — 판정 불가이므로 거절한다
        raise AuthError(503, str(e)) from e

    try:
        resp = _client().get(
            f"{host}{ADMIN_ME_PATH}",
            headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
        )
    except httpx.HTTPError as e:
        raise AuthError(503, f"인증 서버에 연결할 수 없습니다: {type(e).__name__}") from e

    if resp.status_code == 200:
        profile = _profile(resp)
        _cache[key] = (time.time() + _CACHE_TTL, profile)  # 실패는 캐시하지 않는다
        return profile
    if resp.status_code == 401:
        raise AuthError(401, "토큰이 만료되었거나 유효하지 않습니다")
    if resp.status_code == 403:
        raise AuthError(403, "Gravit 관리자만 사용할 수 있습니다")
    raise AuthError(503, f"인증 서버 응답을 해석할 수 없습니다 (status {resp.status_code})")


def _profile(resp: httpx.Response) -> dict:
    """200 본문(운영자 프로필). JSON이 아니거나 객체가 아니면 빈 dict로 둔다 — 인증 판정은 상태코드가 한다."""
    try:
        body = resp.json()
    except ValueError:
        return {}
    return body if isinstance(body, dict) else {}
