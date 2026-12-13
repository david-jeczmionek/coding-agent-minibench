from solution import flatten


def test_example_nested():
    assert flatten([1, [2, (3, "ab")], [[4]]]) == [1, 2, 3, "ab", 4]


def test_example_kept_whole():
    assert flatten([{"k": 1}, [b"xy", {5}]]) == [{"k": 1}, b"xy", {5}]
