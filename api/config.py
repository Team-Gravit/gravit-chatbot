"""gravitchat 설정 — 모델 ID·API 엔드포인트는 여기 한 곳에만 둔다.

환경변수는 import 시점이 아니라 사용 시점에 env()를 통해서만 읽는다.
.env 로드도 첫 env() 호출 때 1회만 수행된다.
"""

import os
from pathlib import Path

_dotenv_loaded = False

# Gemini maxOutputTokens (2.5 계열은 thinking 토큰도 여기 포함되므로 여유 있게)
MAX_TOKENS = 8192

# 질의당 도구 호출 상한 — 폭주 방지
MAX_TOOL_CALLS = 8

# read_page 블록 재귀 깊이 제한 — 깊게 중첩된 페이지의 조회 지연 방지
MAX_BLOCK_DEPTH = 3

GEMINI_API_BASE = "https://generativelanguage.googleapis.com/v1beta"

NOTION_API_BASE = "https://api.notion.com/v1"
NOTION_VERSION = "2022-06-28"


def _load_dotenv() -> None:
    """gravit-chatbot/.env를 읽어, 아직 없는 환경변수만 채운다. export된 값이 우선."""
    path = Path(__file__).resolve().parent.parent / ".env"
    if not path.exists():
        return
    for line in path.read_text().splitlines():
        line = line.strip().removeprefix("export ")
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, _, value = line.partition("=")
        os.environ.setdefault(key.strip(), value.strip().strip("'\""))


def env(key: str, default: str | None = None) -> str | None:
    """환경변수 읽기의 단일 통로. 첫 호출에 .env를 로드한다."""
    global _dotenv_loaded
    if not _dotenv_loaded:
        _load_dotenv()
        _dotenv_loaded = True
    return os.environ.get(key, default)


def model_id() -> str:
    # Gemini generateContent 공통 인터페이스라 다른 Gemini 모델로 교체 시 이 값만 바꾸면 된다.
    # 신규 프로젝트에는 2.5 계열이 제공되지 않는다. lite 선택 이유: 무료 티어 호출 한도 최대화
    # (품질이 아쉬우면 gemini-3.6-flash / gemini-3.7-flash로 올려 비교)
    return env("GRAVITCHAT_MODEL_ID", "gemini-3.5-flash-lite")


def gemini_api_key() -> str:
    key = env("GEMINI_API_KEY")
    if not key:
        raise SystemExit(
            "GEMINI_API_KEY 환경변수가 필요합니다. "
            "https://aistudio.google.com/apikey 에서 발급해 설정하세요."
        )
    return key


# --- Gravit 백오피스 인증 ---

def gravit_api_host() -> str:
    """관리자 토큰을 되던져 검증할 Gravit 백오피스 주소 (예: https://api.gravit.co.kr)."""
    host = env("GRAVIT_API_HOST")
    if not host:
        raise SystemExit(
            "GRAVIT_API_HOST 환경변수가 필요합니다. "
            "관리자 토큰을 검증할 Gravit 백오피스 주소를 설정하세요. 예: https://api.gravit.co.kr"
        )
    return host.rstrip("/")


def dev_no_auth() -> bool:
    """검증 전체를 건너뛰는 로컬 전용 플래그.

    web/ UI는 관리자 토큰을 발급받을 수단이 없어 이 모드에서만 쓸 수 있다.
    배포본에서 실수로 켜지는 일이 없도록 Vercel 환경에서는 값과 무관하게 무시한다.
    """
    if env("VERCEL"):
        return False
    return (env("GRAVITCHAT_DEV_NO_AUTH", "") or "").strip().lower() in {"true", "1", "yes"}


def cors_origins() -> list[str]:
    """web 프론트를 별도 도메인으로 배포할 때 허용할 출처 (쉼표 구분). 미설정 시 전체 허용."""
    return [o.strip() for o in env("GRAVITCHAT_CORS_ORIGINS", "*").split(",")]


# --- Notion ---

def notion_configured() -> bool:
    return bool(env("NOTION_TOKEN"))


def notion_token() -> str:
    token = env("NOTION_TOKEN")
    if not token:
        raise SystemExit("NOTION_TOKEN 환경변수가 필요합니다. Notion Integration 토큰을 발급해 설정하세요.")
    return token


def notion_workspace() -> str:
    """워크스페이스 URL 슬러그 (예: app.notion.com/p/gravit/... 의 "gravit").

    설정하면 출처 링크를 app.notion.com/p/<slug>/<id> 형식으로 만든다.
    """
    return env("NOTION_WORKSPACE", "")


# --- Jira ---

def jira_configured() -> bool:
    return bool(env("JIRA_BASE_URL") and env("JIRA_EMAIL") and env("JIRA_API_TOKEN"))


def jira_base_url() -> str:
    url = env("JIRA_BASE_URL", "")
    if not url:
        raise SystemExit(
            "JIRA_BASE_URL 환경변수가 필요합니다. 예: https://<사이트>.atlassian.net"
        )
    return url.rstrip("/")


def jira_email() -> str:
    return env("JIRA_EMAIL", "")


def jira_api_token() -> str:
    return env("JIRA_API_TOKEN", "")
