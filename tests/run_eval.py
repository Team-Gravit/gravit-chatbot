"""골든 셋 평가 러너 — tests/eval_questions.jsonl의 질문을 실제로 수행해 채점한다.

실행: gravit-chatbot/ 에서
  python -m tests.run_eval              # 전체 1회
  python -m tests.run_eval --repeat 5   # 문항당 5회 (라우팅 일관성 측정)
  python -m tests.run_eval --id be-convention   # 특정 문항만

실제 Gemini·Notion·Jira를 호출한다 (무료 티어 한도 소모 — 문항당 Gemini 2~4회).
프롬프트·도구·workspace_map·모델 변경 후 반드시 이걸 돌려 회귀 여부를 확인한다.

문항 필드:
  question            질문
  today               (선택) 날짜 고정 "YYYY-MM-DD(요일)" — 시간 상대 질문의 정답 불변화
  expect_contains     답변에 있어야 할 것들. 각 항목은 "a|b" 대안 허용 (정규식)
  expect_not_contains 답변에 있으면 안 되는 것들 (정규식)
  expect_tools        호출됐어야 할 도구 목록 — 전부 호출돼야 통과 (항목별 "a|b" 대안 허용)
  expect_not_tools    호출되면 안 되는 도구 목록
  note                문항의 의도 (왜 이 문항이 골든셋에 있는지)
"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

from api.core.provider import ChatError, run_turn

QUESTIONS = Path(__file__).resolve().parent / "eval_questions.jsonl"


def load_questions(only_id: str | None) -> list[dict]:
    items = [json.loads(line) for line in QUESTIONS.read_text().splitlines() if line.strip()]
    if only_id:
        items = [q for q in items if q["id"] == only_id]
        if not items:
            sys.exit(f"해당 id 문항 없음: {only_id}")
    return items


def grade(q: dict, answer: str, tool_calls: list[str]) -> list[str]:
    """실패 사유 목록을 반환한다 (비면 통과)."""
    failures = []
    for pattern in q.get("expect_contains", []):
        if not re.search(pattern, answer):
            failures.append(f"답변에 없음: /{pattern}/")
    for pattern in q.get("expect_not_contains", []):
        if re.search(pattern, answer):
            failures.append(f"답변에 있으면 안 됨: /{pattern}/")
    called = " ".join(tool_calls)
    for pattern in q.get("expect_tools", []):
        if not re.search(pattern, called):
            failures.append(f"도구 미호출: {pattern} (실제: {tool_calls or '없음'})")
    for pattern in q.get("expect_not_tools", []):
        if re.search(pattern, called):
            failures.append(f"도구 호출 금지 위반: {pattern} (실제: {tool_calls})")
    return failures


def run_one(q: dict) -> tuple[bool, list[str], dict]:
    tool_calls: list[str] = []

    def on_log(message: str) -> None:
        tool_calls.append(message.split("(")[0])

    try:
        answer, _, usage = run_turn(q["question"], [], on_log=on_log, today=q.get("today"))
    except ChatError as e:
        return False, [f"턴 실패: {e}"], {}
    return (not (failures := grade(q, answer, tool_calls))), failures, usage


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repeat", type=int, default=1)
    parser.add_argument("--id", default=None)
    # 무료 티어 RPM 보호 — 한 문항이 Gemini를 2~4회 부르므로 문항 사이를 띄운다
    parser.add_argument("--pause", type=float, default=20.0)
    args = parser.parse_args()

    questions = load_questions(args.id)
    total_pass = total_run = 0
    tokens = 0

    first = True
    for q in questions:
        results = []
        for _ in range(args.repeat):
            if not first:
                time.sleep(args.pause)
            first = False
            ok, failures, usage = run_one(q)
            results.append((ok, failures))
            tokens += usage.get("inputTokens", 0) + usage.get("outputTokens", 0)
        passed = sum(ok for ok, _ in results)
        total_pass += passed
        total_run += len(results)
        mark = "✅" if passed == len(results) else ("⚠️" if passed else "❌")
        print(f"{mark} {q['id']}: {passed}/{len(results)}")
        for ok, failures in results:
            for f in failures:
                print(f"     - {f}")

    print(f"\n합계: {total_pass}/{total_run} 통과 · 토큰 {tokens:,}")
    sys.exit(0 if total_pass == total_run else 1)


if __name__ == "__main__":
    main()
