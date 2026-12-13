from solution import flatten


def test_example_nested():
    assert flatten([1, [2, (3, "ab")], [[4]]]) == [1, 2, 3, "ab", 4]


def test_example_kept_whole():
    assert flatten([{"k": 1}, [b"xy", {5}]]) == [{"k": 1}, b"xy", {5}]


def test_strings_and_empty_string():
    assert flatten(["abc", ["", "d"]]) == ["abc", "", "d"]


def test_empty_containers_vanish():
    assert flatten([[], (), [[], [()]], 1]) == [1]
    assert flatten([]) == [] and flatten(()) == []


def test_tuple_input_and_none():
    assert flatten((None, (0, [False]))) == [None, 0, False]


def test_other_iterables_kept_whole():
    r, fs = range(3), frozenset({1})
    assert flatten([r, fs, bytearray(b"z")]) == [r, fs, bytearray(b"z")]


def test_dict_identity_kept():
    d = {"a": [1, 2]}
    out = flatten([[d]])
    assert out == [d] and out[0] is d


def test_very_deep_nesting():
    deep = [1]
    for _ in range(10_000):
        deep = [deep, 2]
    out = flatten(deep)
    assert out[0] == 1 and len(out) == 10_001 and out[-1] == 2


def test_input_not_modified():
    data = [1, [2, [3]], (4,)]
    flatten(data)
    assert data == [1, [2, [3]], (4,)]


def test_order_preserved_wide():
    data = [[i, (i + 0.5,)] for i in range(1000)]
    out = flatten(data)
    assert out[:4] == [0, 0.5, 1, 1.5] and len(out) == 2000
