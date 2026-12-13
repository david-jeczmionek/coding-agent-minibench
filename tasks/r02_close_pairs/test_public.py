from solution import count_close_pairs


def test_example_ints():
    assert count_close_pairs([1, 5, 3, 3], 2) == 5


def test_example_float_rounding():
    assert count_close_pairs([0.1, 0.4], 0.3) == 0
