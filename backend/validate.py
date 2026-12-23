import ast
import re

from judging_tags import ALLOWED_TAGS

DIFFICULTIES = ["Easy", "Medium", "Hard"]
SLUG_PATTERN = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
OPTIONAL_STRING_LISTS = ["topics", "constraints", "hints", "follow_ups"]


def is_code_line(line):
    stripped = line.strip()
    return stripped != "" and not stripped.startswith("#")


def get_indent(line):
    return len(line) - len(line.lstrip())


def fill_empty_bodies(code):
    lines = code.split("\n")
    filled = []
    for index, line in enumerate(lines):
        filled.append(line)
        if not is_code_line(line) or not line.rstrip().endswith(":"):
            continue
        next_code_line = None
        for later_line in lines[index + 1:]:
            if is_code_line(later_line):
                next_code_line = later_line
                break
        if next_code_line is None or get_indent(next_code_line) <= get_indent(line):
            filled.append(" " * (get_indent(line) + 4) + "pass")
    return "\n".join(filled)


def validate_question(question):
    if not isinstance(question, dict):
        return ["File must contain a single JSON object"]

    errors = []

    for field in ["title", "problem_slug", "difficulty", "description"]:
        value = question.get(field)
        if not isinstance(value, str) or value.strip() == "":
            errors.append(f"'{field}' must be a non-empty string")

    slug = question.get("problem_slug")
    if isinstance(slug, str) and slug and not SLUG_PATTERN.match(slug):
        errors.append("'problem_slug' must be lowercase words separated by dashes, e.g. 'two-sum'")

    difficulty = question.get("difficulty")
    if isinstance(difficulty, str) and difficulty and difficulty not in DIFFICULTIES:
        errors.append("'difficulty' must be one of Easy, Medium, Hard")

    examples = question.get("examples")
    if not isinstance(examples, list) or len(examples) == 0:
        errors.append("'examples' must be a non-empty list")
    else:
        for number, example in enumerate(examples, start=1):
            if not isinstance(example, dict) or not isinstance(example.get("example_text"), str):
                errors.append(f"Example {number} must be an object with an 'example_text' string")

    for field in OPTIONAL_STRING_LISTS:
        value = question.get(field, [])
        if not isinstance(value, list) or not all(isinstance(item, str) for item in value):
            errors.append(f"'{field}' must be a list of strings")

    # Optional. When present, it replaces the automatic guess from the description (an empty list means order matters).
    if "judging_tags" in question:
        tags = question["judging_tags"]
        if not isinstance(tags, list) or not all(tag in ALLOWED_TAGS for tag in tags):
            errors.append(f"'judging_tags' must be a list containing only {', '.join(ALLOWED_TAGS)}")

    snippets = question.get("code_snippets")
    starter = snippets.get("python3") if isinstance(snippets, dict) else None
    if not isinstance(starter, str) or starter.strip() == "":
        errors.append("'code_snippets.python3' must be a non-empty string")
    else:
        try:
            ast.parse(fill_empty_bodies(starter))
        except SyntaxError as error:
            errors.append(f"'code_snippets.python3' has a syntax error on line {error.lineno}: {error.msg}")

    return errors
