import json
import os
import subprocess
import sys

from parse_examples import find_starter_shape

HARNESS_PATH = os.path.join(os.path.dirname(__file__), "..", "runner_harness.py")


def run_harness(starter, code, test_input):
    """Runs the harness the same way the runner does and returns its JSON output."""
    stdin = json.dumps({"code": code, "shape": find_starter_shape(starter), "input": test_input})
    result = subprocess.run([sys.executable, "-I", HARNESS_PATH], input=stdin, capture_output=True, text=True)
    return json.loads(result.stdout)


def test_linked_list_input_and_output_are_converted():
    starter = "class Solution:\n    def reverseList(self, head: Optional[ListNode]) -> Optional[ListNode]:\n        "
    code = (
        "class Solution:\n"
        "    def reverseList(self, head):\n"
        "        previous = None\n"
        "        while head:\n"
        "            head.next, previous, head = previous, head, head.next\n"
        "        return previous\n"
    )
    output = run_harness(starter, code, {"arguments": {"head": [1, 2, 3]}})
    assert output["ok"]
    assert output["result"] == [3, 2, 1]


def test_empty_tree_output_becomes_empty_list():
    starter = "class Solution:\n    def pruneTree(self, root: Optional[TreeNode]) -> Optional[TreeNode]:\n        "
    code = "class Solution:\n    def pruneTree(self, root):\n        return None\n"
    output = run_harness(starter, code, {"arguments": {"root": [0]}})
    assert output["result"] == []


def test_tree_round_trip_keeps_level_order_with_nulls():
    starter = "class Solution:\n    def same(self, root: Optional[TreeNode]) -> Optional[TreeNode]:\n        "
    code = "class Solution:\n    def same(self, root):\n        return root\n"
    output = run_harness(starter, code, {"arguments": {"root": [1, None, 2, 3]}})
    assert output["result"] == [1, None, 2, 3]


def test_in_place_problem_is_judged_on_first_argument():
    starter = "class Solution:\n    def rotate(self, nums: List[int], k: int) -> None:\n        "
    code = "class Solution:\n    def rotate(self, nums, k):\n        nums[:] = nums[-k:] + nums[:-k]\n"
    output = run_harness(starter, code, {"arguments": {"nums": [1, 2, 3, 4], "k": 1}})
    assert output["result"] == [4, 1, 2, 3]


def test_node_reference_inputs_point_into_the_root_tree():
    starter = "class Solution:\n    def lowestCommonAncestor(self, root: 'TreeNode', p: 'TreeNode', q: 'TreeNode') -> 'TreeNode':\n        "
    code = (
        "class Solution:\n"
        "    def lowestCommonAncestor(self, root, p, q):\n"
        "        if root in (None, p, q):\n"
        "            return root\n"
        "        left = self.lowestCommonAncestor(root.left, p, q)\n"
        "        right = self.lowestCommonAncestor(root.right, p, q)\n"
        "        return root if left and right else left or right\n"
    )
    output = run_harness(starter, code, {"arguments": {"root": [3, 5, 1, 6, 2], "p": 6, "q": 2}})
    assert output["result"] == 5


def test_design_problem_runs_operations_in_order():
    starter = "class Counter:\n\n    def __init__(self, start: int):\n        \n\n    def add(self, amount: int) -> int:\n        "
    code = (
        "class Counter:\n"
        "    def __init__(self, start):\n"
        "        self.total = start\n"
        "    def add(self, amount):\n"
        "        self.total += amount\n"
        "        return self.total\n"
    )
    output = run_harness(starter, code, {"operations": ["Counter", "add", "add"], "arguments": [[10], [1], [5]]})
    assert output["result"] == [None, 11, 16]


def test_print_output_is_captured_separately():
    starter = "class Solution:\n    def double(self, n: int) -> int:\n        "
    code = "class Solution:\n    def double(self, n):\n        print('debug', n)\n        return n * 2\n"
    output = run_harness(starter, code, {"arguments": {"n": 4}})
    assert output["result"] == 8
    assert output["stdout"] == "debug 4\n"


def test_errors_point_at_the_users_line():
    starter = "class Solution:\n    def first(self, nums: List[int]) -> int:\n        "
    code = "class Solution:\n    def first(self, nums):\n        return nums[100]\n"
    output = run_harness(starter, code, {"arguments": {"nums": [1]}})
    assert not output["ok"]
    assert 'File "solution.py", line 3' in output["error"]
    assert "IndexError" in output["error"]
    assert "runner_harness" not in output["error"]
