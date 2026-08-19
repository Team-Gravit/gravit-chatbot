"""ADF → 평문 변환기 테스트 — 네트워크 없이 순수 함수만 검증한다."""

from api.jira.adf import adf_to_text


def _text(content: str) -> dict:
    return {"type": "text", "text": content}


def test_paragraph_and_heading():
    doc = {
        "type": "doc",
        "content": [
            {"type": "heading", "attrs": {"level": 2}, "content": [_text("배경")]},
            {"type": "paragraph", "content": [_text("로그인이 "), _text("안 된다")]},
        ],
    }
    assert adf_to_text(doc) == "## 배경\n로그인이 안 된다\n"


def test_lists_and_code():
    doc = {
        "type": "doc",
        "content": [
            {
                "type": "bulletList",
                "content": [
                    {"type": "listItem", "content": [{"type": "paragraph", "content": [_text("하나")]}]},
                    {"type": "listItem", "content": [{"type": "paragraph", "content": [_text("둘")]}]},
                ],
            },
            {"type": "codeBlock", "attrs": {"language": "python"}, "content": [_text("print(1)")]},
        ],
    }
    assert adf_to_text(doc) == "- 하나\n- 둘\n```python\nprint(1)\n```\n"


def test_mention_and_hardbreak():
    doc = {
        "type": "paragraph",
        "content": [
            {"type": "mention", "attrs": {"id": "x", "text": "@강형준"}},
            _text(" 확인 부탁"),
            {"type": "hardBreak"},
            _text("내일까지"),
        ],
    }
    assert adf_to_text(doc) == "@강형준 확인 부탁\n내일까지\n"


def test_unknown_node_falls_back_to_children():
    doc = {"type": "panel", "attrs": {"panelType": "info"}, "content": [{"type": "paragraph", "content": [_text("참고")]}]}
    assert adf_to_text(doc) == "참고\n"


def test_none_and_empty():
    assert adf_to_text(None) == ""
    assert adf_to_text({"type": "doc", "content": []}) == ""
