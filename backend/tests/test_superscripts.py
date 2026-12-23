from superscripts import restore_constraint, restore_description


def test_powers_of_ten_in_constraints():
    assert restore_constraint("2 <= nums.length <= 104") == "2 <= nums.length <= 10^4"
    assert restore_constraint("-109 <= nums[i] <= 109") == "-10^9 <= nums[i] <= 10^9"
    assert restore_constraint("The number of nodes in the tree is in the range [0, 105].") == "The number of nodes in the tree is in the range [0, 10^5]."
    assert restore_constraint("1 <= n <= 2 * 104") == "1 <= n <= 2 * 10^4"


def test_powers_of_two_in_constraints():
    assert restore_constraint("-231 <= x <= 231 - 1") == "-2^31 <= x <= 2^31 - 1"


def test_real_numbers_are_left_alone():
    assert restore_constraint("0 <= allowed.length <= 216") == "0 <= allowed.length <= 216"
    assert restore_constraint("1 <= n <= 100") == "1 <= n <= 100"
    assert restore_constraint("1 <= k <= 1000") == "1 <= k <= 1000"
    assert restore_constraint("nums[i] is 3.105 or 2105") == "nums[i] is 3.105 or 2105"


def test_running_twice_changes_nothing():
    once = restore_constraint("-109 <= nums[i] <= 109")
    assert restore_constraint(once) == once
    once = restore_description("Return it modulo 109 + 7.")
    assert restore_description(once) == once


def test_description_only_fixes_the_modulo():
    assert restore_description("Since the answer may be large, return it modulo 109 + 7.") == "Since the answer may be large, return it modulo 10^9 + 7."
    assert restore_description("return it modulo 109+7") == "return it modulo 10^9+7"
    assert restore_description("For example, 101 and 1100 are deci-binary.") == "For example, 101 and 1100 are deci-binary."
