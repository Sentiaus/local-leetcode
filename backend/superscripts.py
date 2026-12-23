"""Restores exponents the scraper lost in the bank's text: "10^4" became "104", "2^31" became "231".

Only applied where the survey found no real numbers that look like this (see docs/architecture.md):
every constraint, and the "10^9 + 7" modulo in descriptions. Example text is never changed, since
examples are parsed into tests and contain real values like 105.
"""
import re

# 10 followed by exactly one digit 1-9, not part of a longer number and not already an exponent.
POWER_OF_TEN = re.compile(r"(?<![\d.^])10([1-9])(?![\d^])")
# Only 2^31 and 2^63. 216 is left alone: Pyramid Transition's "allowed.length <= 216" is a real 6^3.
POWER_OF_TWO = re.compile(r"(?<![\d.^])2(31|63)(?![\d^])")
MODULO = re.compile(r"(?<![\d.^])10([1-9])(\s*\+\s*7)(?!\d)")


def restore_constraint(text):
    text = POWER_OF_TEN.sub(r"10^\1", text)
    return POWER_OF_TWO.sub(r"2^\1", text)


def restore_description(text):
    return MODULO.sub(r"10^\1\2", text)


def restore_bank_question(question):
    """Fixes a bank question's constraints and description in place."""
    question["constraints"] = [restore_constraint(constraint) for constraint in question.get("constraints", [])]
    question["description"] = restore_description(question["description"])
