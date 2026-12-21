"""Talks to the real runner container. Run with: docker compose --profile test run --rm tests"""
import json
import urllib.request

import pytest

import judge


def runner_is_reachable():
    try:
        urllib.request.urlopen(judge.RUNNER_URL + "/health", timeout=2)
        return True
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not runner_is_reachable(), reason="runner container is not reachable")


def run_code(code):
    return judge.send_to_runner(code, "")


def last_error_line(result):
    lines = result["stderr"].strip().splitlines()
    return lines[-1] if lines else ""


def test_infinite_loop_is_killed_at_the_time_limit():
    result = run_code("while True: pass")
    assert result["timed_out"]


def test_large_allocation_hits_the_memory_limit():
    result = run_code("x = bytearray(1024 * 1024 * 1024)")
    assert "MemoryError" in last_error_line(result)


def test_network_access_is_blocked():
    result = run_code("import urllib.request\nurllib.request.urlopen('http://example.com', timeout=3)")
    assert result["exit_code"] != 0
    assert "URLError" in last_error_line(result)


def test_app_files_are_read_only():
    result = run_code("open('/app/hacked.txt', 'w').write('x')")
    assert "Read-only file system" in last_error_line(result)


def test_fork_bomb_is_contained_and_runner_keeps_working():
    run_code("import os\nwhile True:\n    os.fork()")
    result = run_code("print('still alive')")
    assert result["stdout"] == "still alive\n"


TWO_SUM_STARTER = "class Solution:\n    def twoSum(self, nums: List[int], target: int) -> List[int]:\n        "
TWO_SUM_DESCRIPTION = "Return indices of the two numbers that add up to target. You can return the answer in any order."
TWO_SUM_TESTS = [
    {"id": 1, "input": {"arguments": {"nums": [2, 7, 11, 15], "target": 9}}, "expected": [0, 1]},
    {"id": 2, "input": {"arguments": {"nums": [3, 2, 4], "target": 6}}, "expected": [1, 2]},
    {"id": 3, "input": {"arguments": {"nums": [3, 3], "target": 6}}, "expected": [0, 1]},
]


def test_correct_two_sum_passes_every_test():
    code = (
        "class Solution:\n"
        "    def twoSum(self, nums, target):\n"
        "        seen = {}\n"
        "        for index, number in enumerate(nums):\n"
        "            if target - number in seen:\n"
        "                return [index, seen[target - number]]\n"
        "            seen[number] = index\n"
    )
    verdict = judge.run_tests(code, TWO_SUM_STARTER, TWO_SUM_DESCRIPTION, TWO_SUM_TESTS)
    assert verdict["passed"] == 3


def test_wrong_two_sum_reports_expected_and_actual():
    code = "class Solution:\n    def twoSum(self, nums, target):\n        return [0, 0]\n"
    verdict = judge.run_tests(code, TWO_SUM_STARTER, TWO_SUM_DESCRIPTION, TWO_SUM_TESTS)
    assert verdict["passed"] == 0
    assert verdict["results"][0]["expected"] == [0, 1]
    assert verdict["results"][0]["actual"] == [0, 0]


def test_lru_cache_design_problem():
    starter = (
        "class LRUCache:\n\n"
        "    def __init__(self, capacity: int):\n        \n\n"
        "    def get(self, key: int) -> int:\n        \n\n"
        "    def put(self, key: int, value: int) -> None:\n        "
    )
    code = (
        "class LRUCache:\n"
        "    def __init__(self, capacity):\n"
        "        self.capacity = capacity\n"
        "        self.data = OrderedDict()\n"
        "    def get(self, key):\n"
        "        if key not in self.data:\n"
        "            return -1\n"
        "        self.data.move_to_end(key)\n"
        "        return self.data[key]\n"
        "    def put(self, key, value):\n"
        "        self.data[key] = value\n"
        "        self.data.move_to_end(key)\n"
        "        if len(self.data) > self.capacity:\n"
        "            self.data.popitem(last=False)\n"
    )
    tests = [{
        "id": 1,
        "input": {
            "operations": ["LRUCache", "put", "put", "get", "put", "get", "put", "get", "get", "get"],
            "arguments": [[2], [1, 1], [2, 2], [1], [3, 3], [2], [4, 4], [1], [3], [4]],
        },
        "expected": [None, None, None, 1, None, -1, None, -1, 3, 4],
    }]
    verdict = judge.run_tests(code, starter, "Design an LRU cache.", tests)
    assert verdict["passed"] == 1, json.dumps(verdict["results"][0])


def test_solution_that_times_out_is_reported():
    code = "class Solution:\n    def twoSum(self, nums, target):\n        while True:\n            pass\n"
    verdict = judge.run_tests(code, TWO_SUM_STARTER, TWO_SUM_DESCRIPTION, TWO_SUM_TESTS[:1])
    assert verdict["results"][0]["error"] == "Time limit exceeded"
