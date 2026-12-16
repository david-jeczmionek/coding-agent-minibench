import contextlib
import pytest

from solution import parse_coordinate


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


def approx(lat, lon):
    return pytest.approx((lat, lon), abs=1.01e-6)


def test_example_decimal():
    assert same(parse_coordinate("47.3769, 8.5417"), approx(47.3769, 8.5417))


def test_example_dms():
    assert same(parse_coordinate("33°51'35.9\"S 151°12'40.0\"E"), approx(-33.859972, 151.211111))


def test_returns_tuple_of_floats():
    out = parse_coordinate("1, 2")
    assert isinstance(out, tuple) and same(len(out), 2) and all(isinstance(v, float) for v in out)


@pytest.mark.parametrize("text, expected", [
    ("47.3769,8.5417", (47.3769, 8.5417)),
    ("  -33.86 ,  +151.21 ", (-33.86, 151.21)),
    ("90, -180", (90.0, -180.0)),
    ("0.1234567, 0.1234564", (0.123457, 0.123456)),
])
def test_decimal(text, expected):
    assert same(parse_coordinate(text), approx(*expected))


@pytest.mark.parametrize("text, expected", [
    ("N47.3769 E8.5417", (47.3769, 8.5417)),
    ("47.3769N 8.5417E", (47.3769, 8.5417)),
    ("S33.86, W70.5", (-33.86, -70.5)),
    ("n47 e8", (47.0, 8.0)),
    ("47.5 N   8.25 W", (47.5, -8.25)),
])
def test_hemisphere(text, expected):
    assert same(parse_coordinate(text), approx(*expected))


@pytest.mark.parametrize("text, expected", [
    ("47°22'36.8\"N 8°32'30.1\"E", (47.376889, 8.541694)),
    ("47°N 8°W", (47.0, -8.0)),
    ("0°30'S, 0°15'E", (-0.5, 0.25)),
    ("51°28'38\"n 0°0'5.3\"w", (51.477222, -0.001472)),
])
def test_dms(text, expected):
    assert same(parse_coordinate(text), approx(*expected))


@pytest.mark.parametrize("text", [
    "", "hello", "47.3769", "47.3769 8.5417", "91, 0", "0, 180.5", "-90.5, 0",
    "E8.5 N47.3", "N47 N8", "N-47 E8", "N95 E8",
    "47°60'0\"N 8°0'0\"E", "47°10'60\"N 8°0'0\"E", "8°0'0\"E 47°0'0\"N", "47°22'N",
])
def test_invalid(text):
    with raises_only(ValueError):
        parse_coordinate(text)
