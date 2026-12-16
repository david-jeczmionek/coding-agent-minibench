import contextlib
import pytest

from solution import TokenBucket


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


class Clock:
    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t


def test_example():
    now = [0.0]
    b = TokenBucket(rate=2, capacity=5, clock=lambda: now[0])
    assert same([b.allow() for _ in range(6)], [True, True, True, True, True, False])
    now[0] = 1.0
    assert same(b.tokens, pytest.approx(2.0))
    assert same(b.wait_time(3), pytest.approx(0.5))


def test_starts_full_and_caps_at_capacity():
    c = Clock()
    b = TokenBucket(1, 3, clock=c)
    assert same(b.tokens, pytest.approx(3.0))
    c.t += 1000
    assert same(b.tokens, pytest.approx(3.0))


def test_refused_request_consumes_nothing():
    c = Clock()
    b = TokenBucket(1, 4, clock=c)
    assert b.allow(3)
    assert not b.allow(2)
    assert same(b.tokens, pytest.approx(1.0))


def test_fractional_costs_and_refill():
    c = Clock()
    b = TokenBucket(0.5, 2, clock=c)
    assert b.allow(1.5) and not b.allow(1.0)
    c.t += 1.0
    assert same(b.tokens, pytest.approx(1.0)) and b.allow(1.0)


def test_wait_time_zero_when_available_and_no_consumption():
    c = Clock()
    b = TokenBucket(10, 10, clock=c)
    assert same(b.wait_time(5), 0.0)
    assert same(b.tokens, pytest.approx(10.0))


def test_wait_time_then_allow():
    c = Clock()
    b = TokenBucket(4, 8, clock=c)
    assert b.allow(8)
    w = b.wait_time(2)
    assert same(w, pytest.approx(0.5))
    c.t += w
    assert b.allow(2)


def test_clock_going_backwards():
    c = Clock(50.0)
    b = TokenBucket(1, 5, clock=c)
    b.allow(5)
    c.t = 40.0
    assert same(b.tokens, pytest.approx(0.0))
    c.t = 41.0
    assert same(b.tokens, pytest.approx(0.0))
    c.t = 52.0
    assert same(b.tokens, pytest.approx(2.0))


def test_tokens_is_read_only():
    b = TokenBucket(1, 1, clock=Clock())
    with raises_only(AttributeError):
        b.tokens = 5


@pytest.mark.parametrize("rate, capacity", [(0, 5), (-1, 5), (1, 0), (1, -2)])
def test_invalid_construction(rate, capacity):
    with raises_only(ValueError):
        TokenBucket(rate, capacity, clock=Clock())


@pytest.mark.parametrize("cost", [0, -1, 5.5])
def test_invalid_cost(cost):
    b = TokenBucket(1, 5, clock=Clock())
    with raises_only(ValueError):
        b.allow(cost)
    with raises_only(ValueError):
        b.wait_time(cost)


def test_default_clock_works():
    b = TokenBucket(1000, 2)
    assert b.allow() and b.allow()
