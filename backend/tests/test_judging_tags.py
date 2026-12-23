from judging_tags import detect_judging_tags


def detect(description, example_texts=()):
    return detect_judging_tags(description, [{"example_text": text} for text in example_texts])


def test_return_in_any_order_relaxes_the_outer_list():
    assert detect("You can return the answer in any order.") == ["any-order"]
    assert detect("Note that the returned array may be in any order.") == ["any-order"]
    assert detect("Return a list of the names with any order you want.") == ["any-order"]


def test_any_order_about_the_problem_does_not_count():
    assert detect("Tasks can be completed in any order, but there's a constraint.") == []
    assert detect("You can order the deck in any order you want.") == []
    assert detect("The input is not given in any order.") == []


def test_three_sum_phrase_in_an_example_relaxes_both_levels():
    tags = detect(
        "Return all the triplets that sum to zero.",
        ["Explanation: Notice that the order of the output and the order of the triplets does not matter."],
    )
    assert tags == ["any-order", "inner-any-order"]


def test_order_of_the_output_does_not_matter_is_outer_only():
    assert detect("The order of the output does not matter.") == ["any-order"]


def test_no_order_phrase_means_order_matters():
    assert detect("Return the indices of the two numbers.") == []


def test_non_breaking_spaces_are_handled():
    assert detect("You can return the answer\xa0in any order.") == ["any-order"]
