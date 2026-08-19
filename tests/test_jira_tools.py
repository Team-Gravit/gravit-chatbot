"""Jira 도구 테스트 — API를 페이크 클라이언트로 대체해 네트워크 없이 검증한다.

응답 형태는 Jira Cloud REST v3 실제 스키마를 따른다 (search/jql, issue, comment).
"""

from api.jira.tools import run_tool


def _adf(text: str) -> dict:
    return {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}


def _issue(key: str, summary: str, *, itype="작업", status="진행 중", assignee=None, parent=None, due=None) -> dict:
    fields = {
        "summary": summary,
        "status": {"name": status},
        "issuetype": {"name": itype},
        "assignee": {"displayName": assignee} if assignee else None,
        "priority": {"name": "Medium"},
        "updated": "2026-08-19T10:00:00.000+0900",
        "duedate": due,
    }
    if parent:
        fields["parent"] = {"key": parent[0], "fields": {"summary": parent[1]}}
    return {"key": key, "fields": fields}


class FakeJira:
    base_url = "https://xunssoie.atlassian.net"

    def __init__(self):
        self.last_jql = None
        self.last_max_results = None

    def browse_url(self, key: str) -> str:
        return f"{self.base_url}/browse/{key}"

    def search(self, jql: str, max_results: int = 20) -> dict:
        self.last_jql, self.last_max_results = jql, max_results
        return {
            "issues": [
                _issue("GRAVIT-12", "로그인 버그 수정", itype="버그", assignee="강형준",
                       parent=("GRAVIT-3", "1차 안정화"), due="2026-08-22"),
                _issue("GRAVIT-3", "1차 안정화", itype="에픽"),
            ]
        }

    def issue(self, key: str) -> dict:
        data = _issue(key, "로그인 버그 수정", itype="버그", assignee="강형준", parent=("GRAVIT-3", "1차 안정화"))
        data["fields"].update(
            reporter={"displayName": "한준서"},
            labels=["auth", "hotfix"],
            created="2026-08-15T09:00:00.000+0900",
            description=_adf("소셜 로그인 후 토큰 갱신이 실패한다"),
        )
        return data

    def comments(self, key: str, max_results: int = 5) -> dict:
        return {  # API는 최신순(-created)으로 준다
            "comments": [
                {"created": "2026-08-19", "author": {"displayName": "정석환"}, "body": _adf("리프레시 로직 수정함")},
                {"created": "2026-08-18", "author": {"displayName": "강형준"}, "body": _adf("원인 파악 중")},
            ]
        }

    def projects(self) -> dict:
        return {"values": [{"key": "GRAVIT", "name": "Gravit"}]}


def test_list_projects():
    assert run_tool(FakeJira(), "list_jira_projects", {}) == "- GRAVIT: Gravit"


def test_search_renders_epic_and_url():
    out = run_tool(FakeJira(), "search_jira_issues", {"jql": "project = GRAVIT"})
    assert "[GRAVIT-12] 로그인 버그 수정" in out
    assert "assignee: 강형준" in out
    assert "epic: GRAVIT-3 1차 안정화" in out
    assert "url: https://xunssoie.atlassian.net/browse/GRAVIT-12" in out
    # 에픽 자신은 parent가 없으므로 epic 줄이 붙지 않는다
    epic_block = out.split("- [GRAVIT-3]")[1]
    assert "epic:" not in epic_block


def test_search_clamps_max_results():
    fake = FakeJira()
    run_tool(fake, "search_jira_issues", {"jql": "project = GRAVIT", "max_results": 500})
    assert fake.last_max_results == 50


def test_read_issue_includes_description_and_comments_in_time_order():
    out = run_tool(FakeJira(), "read_jira_issue", {"issue_key": "GRAVIT-12"})
    assert "소셜 로그인 후 토큰 갱신이 실패한다" in out
    assert "reporter: 한준서" in out
    assert "labels: auth, hotfix" in out
    assert "parent: [GRAVIT-3] 1차 안정화" in out
    # 댓글은 시간순(오래된 → 최신)으로 뒤집혀 나온다
    assert out.index("원인 파악 중") < out.index("리프레시 로직 수정함")


def test_unassigned_issue_shows_placeholder():
    class NoAssignee(FakeJira):
        def search(self, jql, max_results=20):
            return {"issues": [_issue("GRAVIT-9", "미할당 태스크")]}

    out = run_tool(NoAssignee(), "search_jira_issues", {"jql": "x"})
    assert "assignee: (없음)" in out
