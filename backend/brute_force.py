import json
import re

import judge
import llm
from compare import results_match

MAX_ATTEMPTS = 3
GENERATED_INPUT_COUNT = 10

BRUTE_FORCE_SYSTEM_PROMPT = (
    "You are an expert Python programmer. Write the simplest, most obviously correct brute-force solution. "
    "Speed does not matter, only correctness. "
    "Reply with only one ```python code block containing the complete class from the starter code."
)


class BruteForceFailed(Exception):
    pass


def extract_code_block(text):
    match = re.search(r"```(?:python|json)?\s*\n(.*?)```", text, re.S)
    if match:
        return match.group(1)
    return text


def describe_question(question):
    examples = "\n\n".join(example["example_text"] for example in question["examples"])
    constraints = "\n".join(question["constraints"])
    return (
        f"Problem: {question['title']}\n\n{question['description']}\n\n"
        f"Examples:\n{examples}\n\n"
        f"Constraints:\n{constraints}\n\n"
        f"Starter code:\n```python\n{question['python_starter']}\n```"
    )


def check_against_examples(code, question, example_tests):
    """Returns (passed, verdict) where verdict is the judge's full result."""
    verdict = judge.run_tests(code, question["python_starter"], question["judging_tags"], example_tests)
    return verdict["passed"] == verdict["total"], verdict


def describe_first_failure(verdict):
    failed = next(result for result in verdict["results"] if not result["passed"])
    if failed["error"]:
        got = f"Error: {failed['error']}"
    else:
        got = f"Got: {json.dumps(failed['actual'])}"
    return f"Input: {json.dumps(failed['input'])}\nExpected: {json.dumps(failed['expected'])}\n{got}"


def generate_brute_force(question, example_tests):
    """Returns {"code", "verified"}. Raises BruteForceFailed if every attempt fails the examples."""
    messages = [
        {"role": "system", "content": BRUTE_FORCE_SYSTEM_PROMPT},
        {"role": "user", "content": describe_question(question)},
    ]

    # Without examples there is nothing to check against, so one attempt is saved as unverified.
    if not example_tests:
        reply = llm.ask_llm(messages, 0.2, 1500)
        return {"code": extract_code_block(reply), "verified": False}

    last_failure = ""
    for _ in range(MAX_ATTEMPTS):
        reply = llm.ask_llm(messages, 0.2, 1500)
        code = extract_code_block(reply)
        passed, verdict = check_against_examples(code, question, example_tests)
        if passed:
            return {"code": code, "verified": True}
        last_failure = describe_first_failure(verdict)
        messages.append({"role": "assistant", "content": reply})
        messages.append({
            "role": "user",
            "content": f"Your solution failed this example.\n{last_failure}\nFix it. Reply with only the code block.",
        })

    raise BruteForceFailed(f"Brute force failed the examples after {MAX_ATTEMPTS} attempts. Last failure:\n{last_failure}")


def is_valid_input(item, shape):
    if not isinstance(item, dict):
        return False
    if shape["kind"] == "function":
        return set(item.keys()) == set(shape["parameters"])
    operations = item.get("operations")
    arguments = item.get("arguments")
    if not isinstance(operations, list) or not isinstance(arguments, list):
        return False
    if len(operations) == 0 or len(operations) != len(arguments):
        return False
    if operations[0] != shape["class_name"]:
        return False
    for operation_arguments in arguments:
        if not isinstance(operation_arguments, list):
            return False
    return True


def generate_inputs(question, shape, example_tests):
    """Asks the LLM for small inputs and returns the ones in the right shape, without duplicates or examples."""
    if shape["kind"] == "function":
        keys = ", ".join(shape["parameters"])
    else:
        keys = "operations, arguments"
    if example_tests:
        sample = example_tests[0]["input"]["arguments"] if shape["kind"] == "function" else example_tests[0]["input"]
        sample_text = f" Example of one object: {json.dumps(sample)}"
    else:
        sample_text = ""

    constraints = "\n".join(f"- {constraint}" for constraint in question["constraints"])
    prompt = (
        describe_question(question)
        + f"\n\nWrite {GENERATED_INPUT_COUNT} small, varied test inputs for this problem.\n\n"
        f"Every input must satisfy ALL of these constraints:\n{constraints}\n\n"
        "Rules:\n"
        "- If the description or constraints say values are unique or distinct, never repeat a value.\n"
        "- If the description guarantees something (for example, that exactly one answer exists), "
        "every input must make that guarantee true.\n"
        "- Respect the minimum sizes in the constraints.\n"
        "- Keep inputs small: lists of at most 8 elements, strings of at most 8 characters, small numbers.\n"
        "- Include edge cases the constraints allow, such as the smallest allowed sizes.\n\n"
        f"Reply with only a JSON array of {GENERATED_INPUT_COUNT} objects. Each object has exactly these keys: {keys}."
        + sample_text
    )
    reply = llm.ask_llm([{"role": "user", "content": prompt}], 0.7, 1500)
    try:
        items = json.loads(extract_code_block(reply))
    except json.JSONDecodeError:
        return []
    if not isinstance(items, list):
        return []

    seen = set()
    for example_test in example_tests:
        example_input = example_test["input"]["arguments"] if shape["kind"] == "function" else example_test["input"]
        seen.add(json.dumps(example_input, sort_keys=True))

    inputs = []
    for item in items[:GENERATED_INPUT_COUNT]:
        if not is_valid_input(item, shape):
            continue
        key = json.dumps(item, sort_keys=True)
        if key in seen:
            continue
        seen.add(key)
        if shape["kind"] == "function":
            inputs.append({"arguments": item})
        else:
            inputs.append(item)
    return inputs


def build_generated_tests(code, shape, inputs):
    """Runs the brute force on each input. Inputs it errors or times out on are dropped."""
    test_cases = []
    for test_input in inputs:
        result = judge.run_test_case(code, shape, {"input": test_input})
        if result["error"] is None:
            test_cases.append({"kind": shape["kind"], "input": test_input, "expected": result["actual"]})
    return test_cases


def recompute_generated_tests(code, shape, judging_tags, old_tests):
    """Runs an edited brute force on the existing generated tests.

    Returns (new_tests, changes). new_tests holds the new expected outputs; inputs the code errors on are dropped.
    changes lists every test whose expected output would differ, with the old and new values, so the user can
    see what an edit would change before saving it.
    """
    new_tests = []
    changes = []
    for old_test in old_tests:
        result = judge.run_test_case(code, shape, {"input": old_test["input"]})
        if result["error"] is not None:
            changes.append({
                "test_case_id": old_test["id"],
                "input": old_test["input"],
                "old_expected": old_test["expected"],
                "new_expected": None,
                "error": result["error"],
            })
            continue
        new_tests.append({"kind": shape["kind"], "input": old_test["input"], "expected": result["actual"]})
        if not results_match(result["actual"], old_test["expected"], judging_tags):
            changes.append({
                "test_case_id": old_test["id"],
                "input": old_test["input"],
                "old_expected": old_test["expected"],
                "new_expected": result["actual"],
                "error": None,
            })
    return new_tests, changes
