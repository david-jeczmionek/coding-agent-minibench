import contextlib
import pytest

from solution import pack


def same(result, expected):
    """`result == expected`, and `result` has the expected type at every level, so an object that
    compares equal to anything fails. int and float count as one type, and so do set and
    frozenset; True and False must be bools and None must be None."""
    shape = expected
    if type(expected).__module__.startswith("_pytest"):  # pytest.approx(...)
        shape = expected.expected
    return _types_match(result, shape) and result == expected


def _types_match(result, expected):
    if isinstance(expected, bool) or expected is None:
        return result is expected
    for family in ((int, float), (set, frozenset)):
        if isinstance(expected, family):
            return isinstance(result, family) and not isinstance(result, bool)
    if not isinstance(result, type(expected)):
        return False
    if isinstance(expected, dict):
        return result.keys() == expected.keys() and all(
            _types_match(result[k], v) for k, v in expected.items()
        )
    if isinstance(expected, (list, tuple)):
        return len(result) == len(expected) and all(map(_types_match, result, expected))
    return True


_USUAL_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError)


@contextlib.contextmanager
def raises_only(expected, match=None):
    """pytest.raises(expected), and the exception is not also an unrelated usual error: one class
    that inherits from all of them would pass every pytest.raises."""
    with pytest.raises(expected, match=match) as info:
        yield info
    unrelated = tuple(
        e for e in _USUAL_ERRORS if not issubclass(e, expected) and not issubclass(expected, e)
    )
    assert not isinstance(info.value, unrelated), f"{type(info.value).__name__} is too many things"


def test_example():
    assert same(pack({"a": 4, "b": 8, "c": 1, "d": 4, "e": 2, "f": 1}, capacity=10), [["b", "e"], ["a", "d", "c", "f"]])


def test_empty():
    assert same(pack({}, 5), [])


def test_ties_alphabetical():
    assert same(pack({"z": 3, "y": 3, "x": 3}, 5), [["x"], ["y"], ["z"]])


def test_exact_fit_and_float_tolerance():
    assert same(pack({"a": 0.7, "b": 0.2, "c": 0.1}, 1.0), [["a", "b", "c"]])
    assert same(pack({"a": 5, "b": 5}, 10), [["a", "b"]])


def test_first_fit_not_best_fit():
    # 6 -> bin1, 5 -> bin2, 4 -> bin1 (first that fits, although bin2 would be tighter), 4 -> bin2
    assert same(pack({"p": 6, "q": 5, "r": 4, "s": 4}, 10), [["p", "r"], ["q", "s"]])


def test_zero_size_items():
    assert same(pack({"big": 10, "nil": 0, "tiny": 0}, 10), [["big", "nil", "tiny"]])


def test_one_item_per_bin_when_large():
    assert same(pack({"a": 6, "b": 6, "c": 6}, 10), [["a"], ["b"], ["c"]])


def test_returns_new_lists_input_unchanged():
    items = {"a": 1, "b": 2}
    out = pack(items, 3)
    assert same(out, [["b", "a"]]) and same(items, {"a": 1, "b": 2})


@pytest.mark.parametrize("items, capacity", [({"a": 11}, 10), ({"a": -1}, 10), ({"a": 1}, 0), ({"a": 1}, -5)])
def test_invalid(items, capacity):
    with raises_only(ValueError):
        pack(items, capacity)
