import contextlib
import pytest

from solution import variance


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


def test_example_population():
    assert same(variance([2, 4, 4, 4, 5, 5, 7, 9], ddof=0), pytest.approx(4.0))


def test_example_large_offset():
    assert same(variance([1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16]), pytest.approx(30.0))


def test_sample_variance_default_ddof():
    assert same(variance([2, 4, 4, 4, 5, 5, 7, 9]), pytest.approx(32 / 7))


def test_very_large_offset_many_values():
    values = [1e12 + i for i in range(1000)]
    assert same(variance(values, ddof=0), pytest.approx((1000 ** 2 - 1) / 12, rel=1e-9))


def test_tiny_spread_around_big_mean():
    values = [1e8 + 0.1, 1e8 + 0.2, 1e8 + 0.3]
    assert same(variance(values), pytest.approx(0.01, rel=1e-6))


def test_generator_consumed_once():
    gen = (x for x in [1.0, 2.0, 3.0, 4.0])
    assert same(variance(gen), pytest.approx(5 / 3))


def test_not_enough_values():
    assert variance([]) is None
    assert variance([5.0]) is None
    assert same(variance([5.0], ddof=0), 0.0)
    assert variance([1, 2], ddof=2) is None


def test_constant_values():
    assert same(variance([3.0] * 50), pytest.approx(0.0, abs=1e-12))


def test_ints_and_negative():
    assert same(variance([-1, 1]), pytest.approx(2.0))


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite(bad):
    with raises_only(ValueError):
        variance([1.0, bad, 2.0])


def test_returns_float():
    assert isinstance(variance([1, 2, 3]), float)
