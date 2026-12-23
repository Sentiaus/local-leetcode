import re

ANY_ORDER = "any-order"
INNER_ANY_ORDER = "inner-any-order"
ALLOWED_TAGS = [ANY_ORDER, INNER_ANY_ORDER]

# Only phrases about the answer count. "Tasks can be completed in any order" or "you can order the deck
# in any order you want" are about the problem, not the output, and must not relax judging.
ANSWER_IN_ANY_ORDER = [
    re.compile(r"\breturn(?:ed)?\b[^.]*\b(?:in|with) any order\b", re.I),
    re.compile(r"\border of the (output|answer|result)\b[^.]*\bdoes not matter\b", re.I),
]
# 3Sum: "the order of the triplets does not matter" means the order inside each triplet is free too.
INNER_IN_ANY_ORDER = re.compile(r"\border of the (?!output\b|answer\b|result\b)\w+\b[^.]*\bdoes not matter\b", re.I)


def detect_judging_tags(description, examples):
    """Guesses judging tags from the question text. Uploaded questions can set judging_tags themselves instead."""
    text = description + "\n" + "\n".join(example.get("example_text", "") for example in examples)
    text = text.replace("\xa0", " ")
    tags = []
    if INNER_IN_ANY_ORDER.search(text):
        tags = [ANY_ORDER, INNER_ANY_ORDER]
    else:
        for pattern in ANSWER_IN_ANY_ORDER:
            if pattern.search(text):
                tags = [ANY_ORDER]
                break
    return tags
