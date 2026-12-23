import json

from judging_tags import ANY_ORDER, INNER_ANY_ORDER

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


def sort_items(items):
    return sorted(items, key=lambda item: json.dumps(item))


def sort_inner_lists(items):
    sorted_items = []
    for item in items:
        if isinstance(item, list):
            sorted_items.append(sort_items(item))
        else:
            sorted_items.append(item)
    return sorted_items


def results_match(actual, expected, judging_tags):
    if values_equal(actual, expected):
        return True
    if not (isinstance(actual, list) and isinstance(expected, list)):
        return False
    if INNER_ANY_ORDER in judging_tags:
        return values_equal(sort_items(sort_inner_lists(actual)), sort_items(sort_inner_lists(expected)))
    # With only any-order, inner lists must still match exactly (Permutations: [1,2,3] is not [3,2,1]).
    if ANY_ORDER in judging_tags:
        return values_equal(sort_items(actual), sort_items(expected))
    return False
