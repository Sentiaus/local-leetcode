import json

import pytest

import brute_force

QUESTION = {
    "title": "Climbing Stairs",
    "description": "Count the ways to climb n stairs.",
    "examples": [{"example_text": "Input: n = 2\nOutput: 2"}],
    "constraints": ["1 <= n <= 45"],
    "python_starter": "class Solution:\n    def climbStairs(self, n: int) -> int:\n        ",
    "judging_tags": [],
}
EXAMPLE_TESTS = [{"id": 1, "input": {"arguments": {"n": 2}}, "expected": 2}]
FUNCTION_SHAPE = {"kind": "function", "method": "climbStairs", "parameters": ["n"], "parameter_types": {}, "return_type": "int"}
DESIGN_SHAPE = {"kind": "design", "class_name": "Counter"}


def code_reply(body):
    return f"```python\nclass Solution:\n    def climbStairs(self, n):\n        {body}\n```"


PASSED = {"passed": 1, "total": 1, "results": [{"passed": True}]}
FAILED = {
    "passed": 0,
    "total": 1,
    "results": [{"passed": False, "input": {"arguments": {"n": 2}}, "expected": 2, "actual": 0, "error": None}],
}


class FakeLLM:
    """Returns the given replies in order and records every conversation it was sent."""

    def __init__(self, replies):
        self.replies = list(replies)
        self.calls = []

    def ask_llm(self, messages, temperature, max_tokens):
        self.calls.append([dict(message) for message in messages])
        return self.replies.pop(0)


def use_fakes(monkeypatch, replies, verdicts=None):
    fake_llm = FakeLLM(replies)
    monkeypatch.setattr(brute_force.llm, "ask_llm", fake_llm.ask_llm)
    if verdicts is not None:
        remaining = list(verdicts)
        monkeypatch.setattr(brute_force.judge, "run_tests", lambda *args: remaining.pop(0))
    return fake_llm


def test_extract_code_block_reads_fenced_code_or_falls_back_to_raw_text():
    assert brute_force.extract_code_block("Here:\n```python\nx = 1\n```\nDone") == "x = 1\n"
    assert brute_force.extract_code_block("x = 1") == "x = 1"


def test_brute_force_that_passes_first_try_is_verified(monkeypatch):
    fake_llm = use_fakes(monkeypatch, [code_reply("return n")], verdicts=[PASSED])
    result = brute_force.generate_brute_force(QUESTION, EXAMPLE_TESTS)
    assert result["verified"]
    assert "return n" in result["code"]
    assert len(fake_llm.calls) == 1


def test_failed_attempt_is_retried_with_the_failure_shown_to_the_model(monkeypatch):
    fake_llm = use_fakes(monkeypatch, [code_reply("return 0"), code_reply("return n")], verdicts=[FAILED, PASSED])
    result = brute_force.generate_brute_force(QUESTION, EXAMPLE_TESTS)
    assert "return n" in result["code"]
    assert len(fake_llm.calls) == 2
    feedback = fake_llm.calls[1][-1]["content"]
    assert "Expected: 2" in feedback
    assert "Got: 0" in feedback


def test_gives_up_after_three_failed_attempts(monkeypatch):
    fake_llm = use_fakes(monkeypatch, [code_reply("return 0")] * 3, verdicts=[FAILED] * 3)
    with pytest.raises(brute_force.BruteForceFailed):
        brute_force.generate_brute_force(QUESTION, EXAMPLE_TESTS)
    assert len(fake_llm.calls) == brute_force.MAX_ATTEMPTS


def test_question_without_examples_gets_one_unverified_attempt(monkeypatch):
    fake_llm = use_fakes(monkeypatch, [code_reply("return n")])
    monkeypatch.setattr(brute_force.judge, "run_tests", lambda *args: pytest.fail("nothing to check against"))
    result = brute_force.generate_brute_force(QUESTION, [])
    assert not result["verified"]
    assert len(fake_llm.calls) == 1


def test_generated_inputs_drop_wrong_keys_duplicates_and_example_copies(monkeypatch):
    reply = json.dumps([{"n": 5}, {"n": 5}, {"steps": 3}, {"n": 2}, "not an object", {"n": 7}])
    use_fakes(monkeypatch, [f"```json\n{reply}\n```"])
    inputs = brute_force.generate_inputs(QUESTION, FUNCTION_SHAPE, EXAMPLE_TESTS)
    assert inputs == [{"arguments": {"n": 5}}, {"arguments": {"n": 7}}]


def test_generated_inputs_that_are_not_json_give_no_inputs(monkeypatch):
    use_fakes(monkeypatch, ["Sure! Here are some inputs: n = 3, n = 4"])
    assert brute_force.generate_inputs(QUESTION, FUNCTION_SHAPE, EXAMPLE_TESTS) == []


def test_design_inputs_need_matching_lengths_and_the_constructor_first(monkeypatch):
    reply = json.dumps([
        {"operations": ["Counter", "add"], "arguments": [[0], [1]]},
        {"operations": ["add", "Counter"], "arguments": [[1], [0]]},
        {"operations": ["Counter", "add"], "arguments": [[0]]},
    ])
    use_fakes(monkeypatch, [reply])
    inputs = brute_force.generate_inputs(QUESTION, DESIGN_SHAPE, [])
    assert inputs == [{"operations": ["Counter", "add"], "arguments": [[0], [1]]}]


def test_inputs_the_brute_force_errors_on_are_dropped(monkeypatch):
    results = [
        {"actual": 8, "error": None},
        {"actual": None, "error": "Time limit exceeded"},
    ]
    monkeypatch.setattr(brute_force.judge, "run_test_case", lambda *args: results.pop(0))
    inputs = [{"arguments": {"n": 5}}, {"arguments": {"n": 1000}}]
    tests = brute_force.build_generated_tests("code", FUNCTION_SHAPE, inputs)
    assert tests == [{"kind": "function", "input": {"arguments": {"n": 5}}, "expected": 8}]


OLD_GENERATED = [
    {"id": 11, "input": {"arguments": {"n": 4}}, "expected": 5},
    {"id": 12, "input": {"arguments": {"n": 5}}, "expected": 8},
    {"id": 13, "input": {"arguments": {"n": 1}}, "expected": 1},
]


def test_recompute_reports_only_tests_whose_expected_output_changes(monkeypatch):
    # The edited code returns n, so n = 1 still matches but n = 4 and n = 5 change.
    monkeypatch.setattr(
        brute_force.judge,
        "run_test_case",
        lambda code, shape, test: {"actual": test["input"]["arguments"]["n"], "error": None},
    )
    new_tests, changes = brute_force.recompute_generated_tests("code", FUNCTION_SHAPE, [], OLD_GENERATED)
    assert [test["expected"] for test in new_tests] == [4, 5, 1]
    assert [(change["test_case_id"], change["old_expected"], change["new_expected"]) for change in changes] == [
        (11, 5, 4),
        (12, 8, 5),
    ]


def test_recompute_reports_errors_as_changes_and_drops_those_tests(monkeypatch):
    monkeypatch.setattr(brute_force.judge, "run_test_case", lambda *args: {"actual": None, "error": "Time limit exceeded"})
    new_tests, changes = brute_force.recompute_generated_tests("code", FUNCTION_SHAPE, [], OLD_GENERATED[:1])
    assert new_tests == []
    assert changes[0]["error"] == "Time limit exceeded"
    assert changes[0]["new_expected"] is None


def test_recompute_with_no_changes(monkeypatch):
    outputs = {4: 5, 5: 8, 1: 1}
    monkeypatch.setattr(
        brute_force.judge,
        "run_test_case",
        lambda code, shape, test: {"actual": outputs[test["input"]["arguments"]["n"]], "error": None},
    )
    new_tests, changes = brute_force.recompute_generated_tests("code", FUNCTION_SHAPE, [], OLD_GENERATED)
    assert changes == []
    assert len(new_tests) == 3
