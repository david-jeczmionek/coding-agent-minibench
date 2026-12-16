import contextlib
import pytest

from solution import parse_duration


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


def test_example_hours_minutes():
    assert same(parse_duration("1h30m"), 5400)


def test_example_days_seconds_comma():
    assert same(parse_duration("2d, 15s"), 172815)


@pytest.mark.parametrize("text, expected", [
    ("45s", 45), ("  45s  ", 45), ("0s", 0), ("1d1h1m1s", 90061), ("1d 1h 1m 1s", 90061),
    ("1H30M", 5400), ("100000s", 100000), ("3m,5s", 185), ("2d 0h", 172800),
])
def test_valid(text, expected):
    assert same(parse_duration(text), expected)


@pytest.mark.parametrize("text", [
    "", "   ", "90", "1h30", "1 h", "1.5h", "-1h", "10x", "h", "1m1h", "1h1h", "1hm", "1s2m", "1w",
])
def test_invalid(text):
    with raises_only(ValueError):
        parse_duration(text)
