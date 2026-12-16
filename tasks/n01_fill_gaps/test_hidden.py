import contextlib
import math

import pytest

from solution import fill_gaps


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


NAN = float("nan")


def test_example_long_gap_kept():
    assert same(fill_gaps([1.0, None, 3.0, None, None, None, 7.0], max_gap=2), [1.0, 2.0, 3.0, None, None, None, 7.0])


def test_example_edge_gap_kept():
    assert same(fill_gaps([None, 2.0, None, 4.0], max_gap=1), [None, 2.0, 3.0, 4.0])


def test_exact_fractions():
    assert same(fill_gaps([0.0, None, None, None, 1.0], 3), [0.0, 0.25, 0.5, 0.75, 1.0])


def test_gap_equal_to_max_is_filled():
    assert same(fill_gaps([10, None, None, 40], 2), [10, 20.0, 30.0, 40])


def test_nan_is_missing():
    out = fill_gaps([1.0, NAN, 3.0, NAN], 5)
    assert same(out, [1.0, 2.0, 3.0, None])


def test_nan_becomes_none_when_not_filled():
    out = fill_gaps([NAN, 1.0, NAN, NAN, 2.0], 1)
    assert out[0] is None and out[2] is None and out[3] is None


def test_max_gap_zero_changes_nothing():
    assert same(fill_gaps([1.0, None, 2.0], 0), [1.0, None, 2.0])


def test_empty_and_all_missing():
    assert same(fill_gaps([], 3), [])
    assert same(fill_gaps([None, None, None], 3), [None, None, None])


def test_negative_and_decreasing():
    out = fill_gaps([-2.0, None, -8.0], 1)
    assert same(out, [-2.0, -5.0, -8.0])


def test_filled_values_are_floats():
    out = fill_gaps([1, None, 2], 1)
    assert same(out, [1, 1.5, 2]) and isinstance(out[1], float)
    out = fill_gaps([1, None, 3], 1)
    assert same(out[1], 2.0) and isinstance(out[1], float)


def test_present_values_unchanged_types():
    out = fill_gaps([1, 2, 3], 1)
    assert same(out, [1, 2, 3]) and all(isinstance(v, int) for v in out)


def test_input_not_modified():
    data = [1.0, None, 3.0, NAN]
    fill_gaps(data, 2)
    assert data[1] is None and math.isnan(data[3]) and same(len(data), 4)


def test_several_gaps():
    data = [0.0, None, 2.0, 2.0, None, None, 5.0, None, None, None, None, 0.0]
    assert same(fill_gaps(data, 3), [0.0, 1.0, 2.0, 2.0, 3.0, 4.0, 5.0, None, None, None, None, 0.0])


def test_negative_max_gap():
    with raises_only(ValueError):
        fill_gaps([1.0], -1)
