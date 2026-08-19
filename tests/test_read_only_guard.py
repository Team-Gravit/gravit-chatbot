"""조회 전용 가드레일 테스트 — 쓰기 엔드포인트 호출은 네트워크에 닿기 전에 차단된다."""

import pytest

from api.jira.client import JiraAPIError, JiraClient
from api.notion.client import NotionAPIError, NotionClient


def _notion() -> NotionClient:
    return NotionClient(token="dummy")


def _jira() -> JiraClient:
    return JiraClient(base_url="https://example.atlassian.net", email="x@y.z", token="dummy")


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/pages"),               # 페이지 생성
        ("PATCH", "/pages/abc"),          # 페이지 수정
        ("PATCH", "/blocks/abc"),         # 블록 수정
        ("DELETE", "/blocks/abc"),        # 블록 삭제
        ("POST", "/databases"),           # DB 생성
    ],
)
def test_notion_write_blocked(method, path):
    with pytest.raises(NotionAPIError, match="쓰기 요청 차단"):
        _notion()._request(method, path)


@pytest.mark.parametrize(
    "method,path",
    [
        ("POST", "/issue"),                       # 이슈 생성
        ("PUT", "/issue/GRAVIT-1"),               # 이슈 수정
        ("DELETE", "/issue/GRAVIT-1"),            # 이슈 삭제
        ("POST", "/issue/GRAVIT-1/comment"),      # 댓글 작성
        ("POST", "/issue/GRAVIT-1/transitions"),  # 상태 전환
    ],
)
def test_jira_write_blocked(method, path):
    with pytest.raises(JiraAPIError, match="쓰기 요청 차단"):
        _jira()._request(method, path)
