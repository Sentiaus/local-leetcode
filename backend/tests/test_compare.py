from compare import allows_any_order, results_match


def test_exact_match():
    assert results_match([0, 1], [0, 1], any_order=False)


def test_order_matters_by_default():
    assert not results_match([1, 0], [0, 1], any_order=False)


def test_any_order_relaxes_outer_list():
    assert results_match([[3], [1, 2]], [[1, 2], [3]], any_order=True)


def test_any_order_does_not_relax_inner_lists():
    assert not results_match([[2, 1], [3]], [[1, 2], [3]], any_order=True)


def test_floats_within_tolerance_match():
    assert results_match(2.000001, 2.0, any_order=False)
    assert not results_match(2.1, 2.0, any_order=False)


def test_true_does_not_equal_one():
    assert not results_match(True, 1, any_order=False)
    assert not results_match(1, True, any_order=False)


def test_any_order_detected_from_description():
    assert allows_any_order("You can return the answer in any order.")
    assert not allows_any_order("Return the indices of the two numbers.")
