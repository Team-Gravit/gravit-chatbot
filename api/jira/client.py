"""Jira Cloud REST API v3 클라이언트 — 사전 적재 없이 조회 시점에 호출한다.

인증은 Basic(계정 이메일 + API 토큰). rate limit(429)은 Retry-After 기반 backoff만 기본 탑재.
검색은 신형 엔드포인트 /search/jql을 쓴다 (구 /search는 2024년 deprecated).
"""

import time

import httpx

from api import config

_MAX_RETRIES = 3

# 검색 결과에 싣는 필드 — 목록 표시에 필요한 것만 (본문·댓글은 read_jira_issue에서)
# parent = 소속 에픽(또는 상위 이슈) — "어느 에픽의 태스크냐"를 목록에서 바로 보여준다
SEARCH_FIELDS = ["summary", "status", "issuetype", "assignee", "priority", "updated", "duedate", "parent"]

ISSUE_FIELDS = SEARCH_FIELDS + ["reporter", "labels", "created", "description"]


class JiraAPIError(Exception):
    pass


class JiraClient:
    def __init__(self, base_url: str | None = None, email: str | None = None, token: str | None = None):
        self.base_url = (base_url or config.jira_base_url()).rstrip("/")
        self._http = httpx.Client(  # 커넥션을 재사용하는 HTTP 세션
            base_url=f"{self.base_url}/rest/api/3",
            auth=(email or config.jira_email(), token or config.jira_api_token()),
            headers={"Accept": "application/json"},
            timeout=30.0,
        )

    def browse_url(self, issue_key: str) -> str:
        return f"{self.base_url}/browse/{issue_key}"

    # 이 챗봇은 조회 전용이다. 쓰기 엔드포인트 호출은 여기서 차단한다.
    def _request(self, method: str, path: str, json: dict | None = None, params: dict | None = None) -> dict:
        read_only = method == "GET" or (method == "POST" and path == "/search/jql")
        if not read_only:
            raise JiraAPIError(f"쓰기 요청 차단(조회 전용 챗봇): {method} {path}")
        for attempt in range(_MAX_RETRIES + 1):
            resp = self._http.request(method, path, json=json, params=params)
            if resp.status_code == 429 and attempt < _MAX_RETRIES:
                time.sleep(float(resp.headers.get("Retry-After", 2**attempt)) + 0.1)
                continue
            if resp.is_error:
                raise JiraAPIError(f"{method} {path} -> {resp.status_code}: {resp.text[:300]}")
            return resp.json()
        raise JiraAPIError(f"{method} {path}: rate limit 재시도 소진")

    # --- 도구 3종이 쓰는 원시 호출 ---

    def search(self, jql: str, max_results: int = 20) -> dict:
        return self._request(
            "POST",
            "/search/jql",
            json={"jql": jql, "maxResults": max_results, "fields": SEARCH_FIELDS},
        )

    def issue(self, issue_key: str) -> dict:
        return self._request("GET", f"/issue/{issue_key}", params={"fields": ",".join(ISSUE_FIELDS)})

    def comments(self, issue_key: str, max_results: int = 5) -> dict:
        # 최신 댓글 우선 — 표시할 때 다시 시간순으로 뒤집는다
        return self._request(
            "GET",
            f"/issue/{issue_key}/comment",
            params={"maxResults": max_results, "orderBy": "-created"},
        )

    def projects(self) -> dict:
        return self._request("GET", "/project/search", params={"maxResults": 50})
