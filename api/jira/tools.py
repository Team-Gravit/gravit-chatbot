"""Jira 도구 — 정의(스키마)와 실행을 함께 둔다."""

from api.jira.adf import adf_to_text
from api.jira.client import JiraClient

TOOL_DEFINITIONS = [
    {
        "name": "list_jira_projects",
        "description": (
            "Jira의 프로젝트 목록(키·이름)을 반환한다. JQL을 만들 프로젝트 키를 모를 때 가장 먼저 호출한다."
        ),
        "input_schema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "search_jira_issues",
        "description": (
            "JQL로 Jira 이슈(에픽·태스크)를 검색한다. 각 이슈의 키·요약·상태·담당자·소속 에픽·마감일·URL을 반환한다. "
            "팀 프로젝트 키는 GRAVIT이다. 자주 쓰는 JQL: "
            "진행 중 이슈 `project = GRAVIT AND statusCategory != Done ORDER BY updated DESC`, "
            "이번 스프린트(에자일) `project = GRAVIT AND sprint in openSprints()`, "
            "에픽 목록 `project = GRAVIT AND issuetype = Epic`, "
            "특정 에픽의 하위 태스크 `parent = GRAVIT-N`, "
            "키워드 검색 `text ~ \"검색어\"`, 마감 임박 `duedate <= endOfWeek()`. "
            "담당자 조건 `assignee = \"이름\"`은 표기가 다르면 결과가 비므로, 비면 조건을 빼고 "
            "전체를 조회해 담당자를 눈으로 확인한다. 결과가 비면 조건을 줄여 다시 검색한다."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "jql": {"type": "string", "description": "JQL 쿼리"},
                "max_results": {"type": "integer", "description": "최대 결과 수 (기본 20, 최대 50)"},
            },
            "required": ["jql"],
            "additionalProperties": False,
        },
    },
    {
        "name": "read_jira_issue",
        "description": (
            "이슈 하나의 상세(설명 본문·보고자·라벨·최근 댓글 포함)를 읽는다. "
            "search_jira_issues로 찾은 이슈의 내용을 확인할 때 호출한다."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "issue_key": {"type": "string", "description": "이슈 키 (예: GRAVIT-123)"},
            },
            "required": ["issue_key"],
            "additionalProperties": False,
        },
    },
]


def run_tool(client: JiraClient, name: str, tool_input: dict) -> str:
    if name == "list_jira_projects":
        return _list_projects(client)
    if name == "search_jira_issues":
        max_results = min(int(tool_input.get("max_results") or 20), 50)
        return _search(client, tool_input["jql"], max_results)
    if name == "read_jira_issue":
        return _read_issue(client, tool_input["issue_key"])
    raise ValueError(f"알 수 없는 도구: {name}")


def _name_of(user: dict | None) -> str:
    return (user or {}).get("displayName", "") or "(없음)"


def _epic_of(fields: dict) -> str:
    parent = fields.get("parent") or {}
    if not parent:
        return ""
    return f"{parent.get('key')} {(parent.get('fields') or {}).get('summary', '')}".strip()


def _summary_line(client: JiraClient, issue: dict) -> str:
    f = issue.get("fields", {})
    key = issue.get("key", "")
    status = (f.get("status") or {}).get("name", "")
    itype = (f.get("issuetype") or {}).get("name", "")
    priority = (f.get("priority") or {}).get("name", "")
    due = f.get("duedate") or "-"
    epic = _epic_of(f)
    line = (
        f"- [{key}] {f.get('summary', '')}\n"
        f"  status: {status} | type: {itype} | assignee: {_name_of(f.get('assignee'))}"
        f" | priority: {priority} | updated: {f.get('updated', '')} | due: {due}\n"
    )
    if epic:
        line += f"  epic: {epic}\n"
    return line + f"  url: {client.browse_url(key)}"


def _list_projects(client: JiraClient) -> str:
    projects = client.projects().get("values", [])
    if not projects:
        return "프로젝트 없음. 계정에 권한이 있는 프로젝트가 없을 수 있다."
    return "\n".join(f"- {p.get('key')}: {p.get('name')}" for p in projects)


def _search(client: JiraClient, jql: str, max_results: int) -> str:
    issues = client.search(jql, max_results=max_results).get("issues", [])
    if not issues:
        return "검색된 이슈 없음. JQL 조건을 줄이거나 프로젝트 키를 확인하라."
    return "\n".join(_summary_line(client, issue) for issue in issues)


def _read_issue(client: JiraClient, issue_key: str) -> str:
    issue = client.issue(issue_key)
    f = issue.get("fields", {})
    parent = f.get("parent") or {}
    lines = [
        f"[{issue.get('key')}] {f.get('summary', '')}",
        f"url: {client.browse_url(issue.get('key', issue_key))}",
        f"status: {(f.get('status') or {}).get('name', '')}"
        f" | type: {(f.get('issuetype') or {}).get('name', '')}"
        f" | priority: {(f.get('priority') or {}).get('name', '')}",
        f"assignee: {_name_of(f.get('assignee'))} | reporter: {_name_of(f.get('reporter'))}",
        f"created: {f.get('created', '')} | updated: {f.get('updated', '')} | due: {f.get('duedate') or '-'}",
    ]
    if f.get("labels"):
        lines.append(f"labels: {', '.join(f['labels'])}")
    if parent:
        lines.append(f"parent: [{parent.get('key')}] {(parent.get('fields') or {}).get('summary', '')}")

    description = adf_to_text(f.get("description")).strip()
    lines.append("---")
    lines.append(description or "(설명 없음)")

    comments = client.comments(issue_key).get("comments", [])
    if comments:
        lines.append("--- 최근 댓글 (오래된 순) ---")
        for c in reversed(comments):  # API는 최신순 — 읽기 좋게 시간순으로
            body = adf_to_text(c.get("body")).strip()
            lines.append(f"[{c.get('created', '')}] {_name_of(c.get('author'))}: {body}")
    return "\n".join(lines)
