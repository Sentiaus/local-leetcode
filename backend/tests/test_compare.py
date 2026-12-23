from compare import results_match


def test_exact_match():
    assert results_match([0, 1], [0, 1], [])


def test_order_matters_without_tags():
    assert not results_match([1, 0], [0, 1], [])


def test_any_order_relaxes_outer_list():
    assert results_match([[3], [1, 2]], [[1, 2], [3]], ["any-order"])


def test_any_order_does_not_relax_inner_lists():
    assert not results_match([[2, 1], [3]], [[1, 2], [3]], ["any-order"])


def test_inner_any_order_relaxes_both_levels():
    # 3Sum: triplets in any order, and the numbers inside each triplet in any order.
    assert results_match([[2, -1, -1], [1, 0, -1]], [[-1, -1, 2], [-1, 0, 1]], ["any-order", "inner-any-order"])


def test_inner_any_order_still_needs_the_same_items():
    assert not results_match([[2, -1, -1]], [[-1, 0, 1]], ["any-order", "inner-any-order"])


def test_floats_within_tolerance_match():
    assert results_match(2.000001, 2.0, [])
    assert not results_match(2.1, 2.0, [])


def test_true_does_not_equal_one():
    assert not results_match(True, 1, [])
    assert not results_match(1, True, [])
