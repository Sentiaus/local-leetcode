import json
import os
import urllib.request

from compare import allows_any_order, results_match
from parse_examples import find_starter_shape

RUNNER_URL = os.environ.get("RUNNER_URL", "http://runner:8001")
HARNESS_PATH = os.path.join(os.path.dirname(__file__), "runner_harness.py")

with open(HARNESS_PATH) as file:
    HARNESS_CODE = file.read()


def send_to_runner(code, stdin):
    request = urllib.request.Request(
        RUNNER_URL + "/run",
        data=json.dumps({"code": code, "stdin": stdin}).encode(),
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=120) as response:
        return json.load(response)


def run_test_case(code, shape, test_case):
    stdin = json.dumps({"code": code, "shape": shape, "input": test_case["input"]})
    runner_result = send_to_runner(HARNESS_CODE, stdin)

    result = {
        "actual": None,
        "error": None,
        "stdout": "",
        "duration_ms": runner_result["duration_ms"],
    }
    if runner_result["timed_out"]:
        result["error"] = "Time limit exceeded"
        return result

    try:
        harness_output = json.loads(runner_result["stdout"])
    except json.JSONDecodeError:
        stderr_lines = runner_result["stderr"].strip().splitlines()
        last_line = stderr_lines[-1] if stderr_lines else f"exit code {runner_result['exit_code']}"
        result["error"] = "Process crashed: " + last_line
        return result

    result["stdout"] = harness_output["stdout"]
    if harness_output["ok"]:
        result["actual"] = harness_output["result"]
    else:
        result["error"] = harness_output["error"]
    return result


def run_tests(code, starter, description, test_cases):
    shape = find_starter_shape(starter)
    any_order = allows_any_order(description)

    results = []
    passed_count = 0
    for test_case in test_cases:
        result = run_test_case(code, shape, test_case)
        passed = result["error"] is None and results_match(result["actual"], test_case["expected"], any_order)
        if passed:
            passed_count += 1
        results.append({
            "test_case_id": test_case["id"],
            "passed": passed,
            "input": test_case["input"],
            "expected": test_case["expected"],
            "actual": result["actual"],
            "error": result["error"],
            "stdout": result["stdout"],
            "duration_ms": result["duration_ms"],
        })

    return {"passed": passed_count, "total": len(test_cases), "results": results}
