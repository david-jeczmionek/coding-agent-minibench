import contextlib
import pytest

from solution import round_to_step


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


def test_example_tie_to_even_multiple():
    assert same(round_to_step(1.125, "0.05"), "1.10")


def test_example_float_as_written():
    assert same(round_to_step(2.675, "0.01"), "2.68")


@pytest.mark.parametrize("value, step, expected", [
    ("2.5", "1", "2"), ("3.5", "1", "4"), ("-2.5", "1", "-2"), ("0.125", "0.25", "0.00"),
    ("0.375", "0.25", "0.50"), (125, "10", "120"), (135, "10", "140"), ("1.175", "0.05", "1.20"),
])
def test_ties_go_to_even_k(value, step, expected):
    assert same(round_to_step(value, step), expected)


@pytest.mark.parametrize("value, step, expected", [
    (1.13, "0.05", "1.15"), (1.12, "0.05", "1.10"), (0.1 + 0.2, "0.1", "0.3"), (7, "0.5", "7.0"),
    ("123456789.125", "0.01", "123456789.12"), ("  4.2  ", "1", "4"), (99.99, "0.25", "100.00"),
])
def test_nearest(value, step, expected):
    assert same(round_to_step(value, step), expected)


def test_places_follow_step_as_written():
    assert same(round_to_step(1, "0.050"), "1.000")
    assert same(round_to_step("1.04", "0.1"), "1.0")


def test_no_negative_zero():
    assert same(round_to_step(-0.01, "0.1"), "0.0")
    assert same(round_to_step("-0.4", "1"), "0")


def test_negative_values():
    assert same(round_to_step(-1.13, "0.05"), "-1.15")


@pytest.mark.parametrize("value, step", [
    (1, "0"), (1, "-0.5"), ("abc", "1"), (1, "x"), (float("nan"), "1"), (float("inf"), "1"), (1, "inf"),
])
def test_invalid(value, step):
    with raises_only(ValueError):
        round_to_step(value, step)
