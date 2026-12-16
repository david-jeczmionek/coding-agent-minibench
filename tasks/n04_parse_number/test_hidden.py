import contextlib
import pytest

from solution import parse_number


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


def test_example_de():
    assert same(parse_number("1.234,5", "de"), pytest.approx(1234.5))


def test_example_percent():
    assert same(parse_number("-12.5%", "en"), pytest.approx(-0.125))


@pytest.mark.parametrize("text, locale, expected", [
    ("1,234.5", "en", 1234.5), ("1234567", "en", 1234567.0), ("1,234,567.25", "en", 1234567.25),
    ("1.234", "de", 1234.0), ("1,234", "de", 1.234), ("1.234", "en", 1.234), ("1,234", "en", 1234.0),
    ("1'234'567.25", "ch", 1234567.25), ("1 234,5", "fr", 1234.5), ("1 234,5", "fr", 1234.5),
    ("1 234 567", "fr", 1234567.0), ("+5", "en", 5.0), ("(5)", "en", -5.0),
    ("(1,234.50)", "en", -1234.5), ("  42  ", "de", 42.0), ("50%", "ch", 0.5), ("(12,5%)", "de", -0.125),
    ("0,05", "fr", 0.05), ("999", "fr", 999.0),
])
def test_valid(text, locale, expected):
    assert same(parse_number(text, locale), pytest.approx(expected))


@pytest.mark.parametrize("text, locale", [
    ("1,23,456", "en"), ("12,34", "en"), ("1.2.3", "en"), ("1,234.5", "de"), ("1'234,5", "ch"),
    ("1,234.5", "fr"), ("", "en"), ("abc", "en"), (".5", "en"), ("5.", "en"), ("-(5)", "en"),
    ("1 234", "en"), ("1,2345", "en"), ("%5", "en"), ("5", "it"), ("--5", "en"), ("1,234 ", "xx"),
])
def test_invalid(text, locale):
    with raises_only(ValueError):
        parse_number(text, locale)


def test_returns_float():
    assert isinstance(parse_number("7", "en"), float)
