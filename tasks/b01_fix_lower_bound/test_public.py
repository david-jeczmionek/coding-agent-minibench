from solution import first_at_least


def test_example_duplicates():
    assert first_at_least([1, 3, 3, 5], 3) == 1


def test_example_past_the_end():
    assert first_at_least([1, 3], 4) == 2
