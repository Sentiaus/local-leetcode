import json

FLOAT_TOLERANCE = 1e-5


def is_number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def values_equal(actual, expected):
    if isinstance(actual, bool) != isinstance(expected, bool):
        return False
    if is_number(actual) and is_number(expected) and (isinstance(actual, float) or isinstance(expected, float)):
        return abs(actual - expected) <= FLOAT_TOLERANCE
    if isinstance(actual, list) and isinstance(expected, list):
        if len(actual) != len(expected):
            return False
        for actual_item, expected_item in zip(actual, expected):
            if not values_equal(actual_item, expected_item):
                return False
        return True
    return actual == expected


def results_match(actual, expected, any_order):
    if values_equal(actual, expected):
        return True
    # Only the outer list's order is ignored; inner lists must still match exactly.
    if any_order and isinstance(actual, list) and isinstance(expected, list):
        sorted_actual = sorted(actual, key=lambda item: json.dumps(item))
        sorted_expected = sorted(expected, key=lambda item: json.dumps(item))
        return values_equal(sorted_actual, sorted_expected)
    return False


def allows_any_order(description):
    return "any order" in description.lower()
