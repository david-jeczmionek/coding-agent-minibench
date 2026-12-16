import contextlib

import pytest
from solution import flatten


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


def test_example_nested():
    assert same(flatten([1, [2, (3, "ab")], [[4]]]), [1, 2, 3, "ab", 4])


def test_example_kept_whole():
    assert same(flatten([{"k": 1}, [b"xy", {5}]]), [{"k": 1}, b"xy", {5}])


def test_strings_and_empty_string():
    assert same(flatten(["abc", ["", "d"]]), ["abc", "", "d"])


def test_empty_containers_vanish():
    assert same(flatten([[], (), [[], [()]], 1]), [1])
    assert same(flatten([]), []) and same(flatten(()), [])


def test_tuple_input_and_none():
    assert same(flatten((None, (0, [False]))), [None, 0, False])


def test_other_iterables_kept_whole():
    r, fs = range(3), frozenset({1})
    assert same(flatten([r, fs, bytearray(b"z")]), [r, fs, bytearray(b"z")])


def test_dict_identity_kept():
    d = {"a": [1, 2]}
    out = flatten([[d]])
    assert same(out, [d]) and out[0] is d


def test_very_deep_nesting():
    deep = [1]
    for _ in range(10_000):
        deep = [deep, 2]
    out = flatten(deep)
    assert same(out[0], 1) and same(len(out), 10_001) and same(out[-1], 2)


def test_input_not_modified():
    data = [1, [2, [3]], (4,)]
    flatten(data)
    assert same(data, [1, [2, [3]], (4,)])


def test_order_preserved_wide():
    data = [[i, (i + 0.5,)] for i in range(1000)]
    out = flatten(data)
    assert same(out[:4], [0, 0.5, 1, 1.5]) and same(len(out), 2000)
