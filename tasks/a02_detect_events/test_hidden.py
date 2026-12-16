import contextlib

import pytest
from solution import detect_events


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


SERIES = [0, 5, 6, 0, 7, 0, 0, 8]


def test_example_plain():
    assert same(detect_events(SERIES, threshold=4), [(1, 2), (4, 4), (7, 7)])


def test_example_merge_and_min_length():
    assert same(detect_events(SERIES, threshold=4, max_gap=1, min_length=3), [(1, 4)])


def test_empty_and_all_missing():
    assert same(detect_events([], 0), [])
    assert same(detect_events([None, None], 0), [])


def test_equal_to_threshold_is_not_exceedance():
    assert same(detect_events([1, 2, 2, 3], threshold=2), [(3, 3)])


def test_missing_sample_breaks_run_and_blocks_merge():
    assert same(detect_events([5, None, 5], threshold=1, max_gap=3), [(0, 0), (2, 2)])
    assert same(detect_events([5, 0, None, 5], threshold=1, max_gap=3), [(0, 0), (3, 3)])


def test_event_at_the_end():
    assert same(detect_events([0, 0, 9, 9], threshold=1), [(2, 3)])


def test_chained_merges():
    assert same(detect_events([5, 0, 5, 0, 5, 0, 0, 5], threshold=1, max_gap=1), [(0, 4), (7, 7)])


def test_large_gap_merges_everything_present():
    assert same(detect_events([5, 0, 0, 0, 5, 0, 5], threshold=1, max_gap=10), [(0, 6)])


def test_min_length_after_merge():
    assert same(detect_events([5, 0, 5, 0, 0, 5, 5], threshold=1, max_gap=1, min_length=3), [(0, 2)])
    assert same(detect_events([5, 5, 0, 5], threshold=1, min_length=3), [])


def test_negative_threshold_and_floats():
    assert same(detect_events([-1.5, -0.5, None, -0.2, -3.0], threshold=-1.0), [(1, 1), (3, 3)])


def test_returns_tuples():
    out = detect_events([5], 1)
    assert same(out, [(0, 0)]) and isinstance(out[0], tuple)


def test_long_series():
    values = ([0] * 3 + [10] * 2) * 20000
    out = detect_events(values, threshold=5)
    assert same(len(out), 20000) and same(out[0], (3, 4)) and same(out[-1], (99998, 99999))
