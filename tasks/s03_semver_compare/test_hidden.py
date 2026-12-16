import contextlib
import itertools

import pytest

from solution import compare_versions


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


CHAIN = ["0.9.9", "1.0.0-0", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
         "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1", "1.2.0", "1.10.0", "2.0.0"]


def test_example_prerelease_lower():
    assert same(compare_versions("1.0.0-alpha", "1.0.0"), -1)


def test_example_numeric_identifiers():
    assert same(compare_versions("1.0.0-beta.11", "1.0.0-beta.2"), 1)


def test_total_order_of_chain():
    for i, j in itertools.combinations(range(len(CHAIN)), 2):
        assert same(compare_versions(CHAIN[i], CHAIN[j]), -1), (CHAIN[i], CHAIN[j])
        assert same(compare_versions(CHAIN[j], CHAIN[i]), 1), (CHAIN[j], CHAIN[i])


@pytest.mark.parametrize("a, b", [
    ("1.0.0", "1.0.0"), ("1.0.0+build.5", "1.0.0+other"), ("1.0.0-alpha+001", "1.0.0-alpha"),
    ("0.0.0", "0.0.0+0"),
])
def test_equal_precedence(a, b):
    assert same(compare_versions(a, b), 0)


@pytest.mark.parametrize("a, b, expected", [
    ("1.0.0-x-y", "1.0.0-x", 1),
    ("1.0.0-alpha-2", "1.0.0-alpha-10", 1),
    ("1.0.0-99999999999999999999", "1.0.0-100", 1),
    ("1.0.0-Beta", "1.0.0-alpha", -1),
    ("10.0.0", "9.99.99", 1),
    ("1.0.0-rc.1+build", "1.0.0", -1),
])
def test_more_orderings(a, b, expected):
    assert same(compare_versions(a, b), expected)


@pytest.mark.parametrize("bad", [
    "1.0", "1", "01.0.0", "1.02.0", "1.0.0-01", "1.0.0-", "1.0.0+", "v1.0.0", "1.0.0-al pha",
    "1.0.0-alpha..1", "1.0.0+build..1", "1.0.0 ", "", "1.0.0-alpha_1", "-1.0.0",
])
def test_invalid(bad):
    with raises_only(ValueError):
        compare_versions(bad, "1.0.0")
    with raises_only(ValueError):
        compare_versions("1.0.0", bad)
