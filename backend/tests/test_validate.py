import ast

from validate import fill_empty_bodies, validate_question


def make_question(**changes):
    question = {
        "title": "Sum Of Two",
        "problem_slug": "sum-of-two",
        "difficulty": "Easy",
        "description": "Return a + b.",
        "examples": [{"example_text": "Input: a = 1, b = 2\nOutput: 3"}],
        "code_snippets": {"python3": "class Solution:\n    def sumOfTwo(self, a: int, b: int) -> int:\n        "},
    }
    question.update(changes)
    return question


def test_fill_empty_bodies_makes_function_starter_parse():
    starter = "class Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        "
    ast.parse(fill_empty_bodies(starter))


def test_fill_empty_bodies_makes_design_starter_with_trailing_comments_parse():
    starter = (
        "class LRUCache:\n\n"
        "    def __init__(self, capacity: int):\n        \n\n"
        "    def get(self, key: int) -> int:\n        \n\n\n"
        "# Your LRUCache object will be instantiated and called as such:\n"
        "# obj = LRUCache(capacity)"
    )
    ast.parse(fill_empty_bodies(starter))


def test_valid_question_has_no_errors():
    assert validate_question(make_question()) == []


def test_non_object_is_rejected():
    assert validate_question([1, 2, 3]) == ["File must contain a single JSON object"]


def test_bad_slug_and_difficulty_are_reported():
    errors = validate_question(make_question(problem_slug="Sum Of Two", difficulty="Trivial"))
    assert len(errors) == 2
    assert "problem_slug" in errors[0]
    assert "difficulty" in errors[1]


def test_question_needs_at_least_one_example():
    errors = validate_question(make_question(examples=[]))
    assert errors == ["'examples' must be a non-empty list"]


def test_starter_syntax_error_reports_line_number():
    broken = {"python3": "class Solution:\n    def sumOfTwo(self, a, b)\n"}
    errors = validate_question(make_question(code_snippets=broken))
    assert len(errors) == 1
    assert "line 2" in errors[0]


def test_judging_tags_are_optional_and_checked():
    assert validate_question(make_question(judging_tags=["any-order", "inner-any-order"])) == []
    assert validate_question(make_question(judging_tags=[])) == []
    errors = validate_question(make_question(judging_tags=["sorted"]))
    assert len(errors) == 1
    assert "judging_tags" in errors[0]
