from solution import max_depth


def test_example_mixed():
    assert max_depth([1, [2, {"a": [3]}], []]) == 4


def test_example_non_containers():
    assert (max_depth("text"), max_depth({}), max_depth((1, [2]))) == (0, 1, 0)
