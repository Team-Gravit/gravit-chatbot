"""tool use 루프 테스트 — Gemini를 페이크 객체로 대체해 네트워크 없이 검증한다."""

import pytest

from api import config
from api.core.agent import ModelResponseError, Toolset, ToolError, ask


def _model_turn(parts: list[dict], finish: str = "STOP", usage: dict | None = None) -> dict:
    return {
        "candidates": [{"content": {"role": "model", "parts": parts}, "finishReason": finish}],
        "usageMetadata": usage or {"promptTokenCount": 10, "candidatesTokenCount": 5},
    }


class FakeGemini:
    """generate() 호출마다 준비된 응답을 순서대로 돌려준다."""

    def __init__(self, responses: list[dict]):
        self._responses = list(responses)
        self.calls: list[list[dict]] = []

    def generate(self, contents, system, function_declarations, max_tokens=0):
        self.calls.append([dict(c) for c in contents])
        return self._responses.pop(0)


def _echo_toolset() -> Toolset:
    def run(name: str, tool_input: dict) -> str:
        if tool_input.get("fail"):
            raise ToolError("의도된 실패")
        return f"{name} 결과: {tool_input.get('q', '')}"

    return Toolset(
        definitions=[
            {
                "name": "echo",
                "description": "테스트용",
                "input_schema": {"type": "object", "properties": {"q": {"type": "string"}}},
            }
        ],
        run=run,
    )


def _quiet(_message: str) -> None:
    pass


def test_plain_answer_without_tools():
    gemini = FakeGemini([_model_turn([{"text": "답변이다"}])])
    answer, contents, usage = ask(gemini, [_echo_toolset()], [{"role": "user", "parts": [{"text": "질문"}]}], _quiet, "sys")
    assert answer == "답변이다"
    assert contents[-1]["role"] == "model"
    assert usage["inputTokens"] == 10 and usage["outputTokens"] == 5


def test_tool_call_then_answer():
    gemini = FakeGemini(
        [
            _model_turn([{"functionCall": {"name": "echo", "args": {"q": "회의록"}}}]),
            _model_turn([{"text": "도구 결과 기반 답변"}]),
        ]
    )
    history = [{"role": "user", "parts": [{"text": "질문"}]}]
    answer, contents, _ = ask(gemini, [_echo_toolset()], history, _quiet, "sys")
    assert answer == "도구 결과 기반 답변"
    # 두 번째 호출에 functionResponse가 들어갔는지 확인
    second_call = gemini.calls[1]
    fr = second_call[-1]["parts"][0]["functionResponse"]
    assert fr["name"] == "echo"
    assert fr["response"] == {"result": "echo 결과: 회의록"}


def test_tool_error_is_returned_to_model_not_raised():
    gemini = FakeGemini(
        [
            _model_turn([{"functionCall": {"name": "echo", "args": {"fail": True}}}]),
            _model_turn([{"text": "오류를 반영한 답변"}]),
        ]
    )
    answer, _, _ = ask(gemini, [_echo_toolset()], [{"role": "user", "parts": [{"text": "q"}]}], _quiet, "sys")
    assert answer == "오류를 반영한 답변"
    assert "error" in gemini.calls[1][-1]["parts"][0]["functionResponse"]["response"]


def test_tool_call_limit():
    call = _model_turn([{"functionCall": {"name": "echo", "args": {}}}])
    responses = [call for _ in range(config.MAX_TOOL_CALLS + 1)] + [_model_turn([{"text": "끝"}])]
    gemini = FakeGemini(responses)
    answer, _, _ = ask(gemini, [_echo_toolset()], [{"role": "user", "parts": [{"text": "q"}]}], _quiet, "sys")
    assert answer == "끝"
    over_limit = gemini.calls[-1][-1]["parts"][0]["functionResponse"]["response"]
    assert "상한" in over_limit["error"]


def test_max_tokens_raises():
    gemini = FakeGemini([_model_turn([{"text": "잘린"}], finish="MAX_TOKENS")])
    with pytest.raises(ModelResponseError):
        ask(gemini, [_echo_toolset()], [{"role": "user", "parts": [{"text": "q"}]}], _quiet, "sys")


def test_blocked_prompt_raises():
    gemini = FakeGemini([{"promptFeedback": {"blockReason": "SAFETY"}}])
    with pytest.raises(ModelResponseError):
        ask(gemini, [_echo_toolset()], [{"role": "user", "parts": [{"text": "q"}]}], _quiet, "sys")
