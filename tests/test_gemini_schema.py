"""도구 정의 → Gemini functionDeclarations 변환 테스트."""

from api.core.gemini import to_function_declarations
from api.jira.tools import TOOL_DEFINITIONS as JIRA_TOOLS
from api.notion.tools import TOOL_DEFINITIONS as NOTION_TOOLS


def _has_additional_properties(schema) -> bool:
    if isinstance(schema, dict):
        return "additionalProperties" in schema or any(_has_additional_properties(v) for v in schema.values())
    return False


def test_all_tools_convert_without_unsupported_keys():
    declarations = to_function_declarations(NOTION_TOOLS + JIRA_TOOLS)
    assert len(declarations) == len(NOTION_TOOLS) + len(JIRA_TOOLS)
    for d in declarations:
        assert d["name"] and d["description"]
        assert not _has_additional_properties(d["parameters"])


def test_tool_names_are_unique():
    names = [t["name"] for t in NOTION_TOOLS + JIRA_TOOLS]
    assert len(names) == len(set(names))
