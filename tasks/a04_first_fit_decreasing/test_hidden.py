import pytest

from solution import pack


def test_example():
    assert pack({"a": 4, "b": 8, "c": 1, "d": 4, "e": 2, "f": 1}, capacity=10) == [["b", "e"], ["a", "d", "c", "f"]]


def test_empty():
    assert pack({}, 5) == []


def test_ties_alphabetical():
    assert pack({"z": 3, "y": 3, "x": 3}, 5) == [["x"], ["y"], ["z"]]


def test_exact_fit_and_float_tolerance():
    assert pack({"a": 0.7, "b": 0.2, "c": 0.1}, 1.0) == [["a", "b", "c"]]
    assert pack({"a": 5, "b": 5}, 10) == [["a", "b"]]


def test_first_fit_not_best_fit():
    # 6 -> bin1, 5 -> bin2, 4 -> bin1 (first that fits, although bin2 would be tighter), 4 -> bin2
    assert pack({"p": 6, "q": 5, "r": 4, "s": 4}, 10) == [["p", "r"], ["q", "s"]]


def test_zero_size_items():
    assert pack({"big": 10, "nil": 0, "tiny": 0}, 10) == [["big", "nil", "tiny"]]


def test_one_item_per_bin_when_large():
    assert pack({"a": 6, "b": 6, "c": 6}, 10) == [["a"], ["b"], ["c"]]


def test_returns_new_lists_input_unchanged():
    items = {"a": 1, "b": 2}
    out = pack(items, 3)
    assert out == [["b", "a"]] and items == {"a": 1, "b": 2}


@pytest.mark.parametrize("items, capacity", [({"a": 11}, 10), ({"a": -1}, 10), ({"a": 1}, 0), ({"a": 1}, -5)])
def test_invalid(items, capacity):
    with pytest.raises(ValueError):
        pack(items, capacity)
