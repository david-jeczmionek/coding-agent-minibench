import contextlib
import pytest

from solution import convert, register_unit, to_metres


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
    register_unit("nmi", 1852)
    assert same(to_metres(2, "nmi"), pytest.approx(3704))
    assert same(convert(1, "nmi", "km"), pytest.approx(1.852))


@pytest.mark.parametrize("value, unit, expected", [
    (5, "m", 5), (2, "km", 2000), (250, "cm", 2.5), (1, "mi", 1609.344), (10, "ft", 3.048), (0, "km", 0), (-3, "cm", -0.03),
])
def test_original_units(value, unit, expected):
    assert same(to_metres(value, unit), pytest.approx(expected, rel=1e-12))


def test_unknown_unit_message():
    with raises_only(ValueError, match="furlong"):
        to_metres(1, "furlong")


def test_case_sensitive():
    with raises_only(ValueError):
        to_metres(1, "KM")


def test_register_and_replace():
    register_unit("league", 4828.032)
    assert same(to_metres(1, "league"), pytest.approx(4828.032))
    register_unit("league", 5556)
    assert same(to_metres(1, "league"), pytest.approx(5556))


def test_register_existing_unit_overrides():
    register_unit("ft", 0.3048006)
    try:
        assert same(to_metres(1, "ft"), pytest.approx(0.3048006))
    finally:
        register_unit("ft", 0.3048)


@pytest.mark.parametrize("name, factor", [("m", 2), ("x", 0), ("y", -1)])
def test_register_invalid(name, factor):
    with raises_only(ValueError):
        register_unit(name, factor)
    assert same(to_metres(1, "m"), 1)


def test_convert_between_units():
    assert same(convert(1, "mi", "km"), pytest.approx(1.609344))
    assert same(convert(3.048, "m", "ft"), pytest.approx(10))
    assert same(convert(7, "cm", "cm"), pytest.approx(7))


def test_convert_unknown():
    with raises_only(ValueError):
        convert(1, "km", "parsec")
    with raises_only(ValueError):
        convert(1, "parsec", "km")
