from parse_examples import find_starter_shape, parse_examples

TWO_SUM_STARTER = "class Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        "
LRU_STARTER = (
    "class LRUCache:\n\n"
    "    def __init__(self, capacity: int):\n        \n\n"
    "    def get(self, key: int) -> int:\n        \n\n"
    "    def put(self, key: int, value: int) -> None:\n        "
)


def example(text):
    return {"example_text": text}


def test_function_example_becomes_arguments_and_expected():
    tests, skipped = parse_examples(
        [example("Input: nums = [2,7,11,15], target = 9\nOutput: [0,1]\nExplanation: nums[0] + nums[1] == 9")],
        TWO_SUM_STARTER,
    )
    assert skipped == []
    assert tests == [{"kind": "function", "input": {"arguments": {"nums": [2, 7, 11, 15], "target": 9}}, "expected": [0, 1]}]


def test_design_example_becomes_operations_and_arguments():
    text = 'Input\n["LRUCache", "put", "get"]\n[[2], [1, 1], [1]]\nOutput\n[null, null, 1]'
    tests, skipped = parse_examples([example(text)], LRU_STARTER)
    assert skipped == []
    assert tests[0]["kind"] == "design"
    assert tests[0]["input"] == {"operations": ["LRUCache", "put", "get"], "arguments": [[2], [1, 1], [1]]}
    assert tests[0]["expected"] == [None, None, 1]


def test_non_breaking_spaces_are_accepted():
    starter = "class Solution:\n    def diagonalSum(self, mat: List[List[int]]) -> int:\n        "
    text = "Input: mat = [[1,2],\n\xa0      [3,4]]\nOutput: 5"
    tests, skipped = parse_examples([example(text)], starter)
    assert skipped == []
    assert tests[0]["input"]["arguments"]["mat"] == [[1, 2], [3, 4]]


def test_example_without_input_and_output_is_skipped_with_reason():
    tests, skipped = parse_examples([example("P   A   H   N\nA P L S I I G")], TWO_SUM_STARTER)
    assert tests == []
    assert skipped == [{"example_num": 1, "reason": "No 'Input' and 'Output' sections found"}]


def test_input_names_must_match_method_parameters():
    tests, skipped = parse_examples([example("Input: numbers = [1,2], target = 3\nOutput: [0,1]")], TWO_SUM_STARTER)
    assert tests == []
    assert "don't match the method parameters" in skipped[0]["reason"]


def test_output_with_extra_text_is_skipped():
    tests, skipped = parse_examples([example("Input: nums = [1,1,2], target = 2\nOutput: 2, nums = [1,2,_]")], TWO_SUM_STARTER)
    assert tests == []
    assert skipped[0]["reason"] == "Output has extra text after the value"


def test_starter_shape_reads_parameter_and_return_types():
    starter = "class Solution:\n    def lowestCommonAncestor(self, root: 'TreeNode', p: 'TreeNode', q: 'TreeNode') -> 'TreeNode':\n        "
    shape = find_starter_shape(starter)
    assert shape["kind"] == "function"
    assert shape["parameters"] == ["root", "p", "q"]
    assert shape["parameter_types"]["p"] == "'TreeNode'"
    assert shape["return_type"] == "'TreeNode'"


def test_starter_shape_for_design_problem():
    assert find_starter_shape(LRU_STARTER) == {"kind": "design", "class_name": "LRUCache"}
