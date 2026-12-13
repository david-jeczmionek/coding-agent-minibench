import pytest

from solution import TokenBucket


class Clock:
    def __init__(self, t=100.0):
        self.t = t

    def __call__(self):
        return self.t


def test_example():
    now = [0.0]
    b = TokenBucket(rate=2, capacity=5, clock=lambda: now[0])
    assert [b.allow() for _ in range(6)] == [True, True, True, True, True, False]
    now[0] = 1.0
    assert b.tokens == pytest.approx(2.0)
    assert b.wait_time(3) == pytest.approx(0.5)


def test_starts_full_and_caps_at_capacity():
    c = Clock()
    b = TokenBucket(1, 3, clock=c)
    assert b.tokens == pytest.approx(3.0)
    c.t += 1000
    assert b.tokens == pytest.approx(3.0)


def test_refused_request_consumes_nothing():
    c = Clock()
    b = TokenBucket(1, 4, clock=c)
    assert b.allow(3)
    assert not b.allow(2)
    assert b.tokens == pytest.approx(1.0)


def test_fractional_costs_and_refill():
    c = Clock()
    b = TokenBucket(0.5, 2, clock=c)
    assert b.allow(1.5) and not b.allow(1.0)
    c.t += 1.0
    assert b.tokens == pytest.approx(1.0) and b.allow(1.0)


def test_wait_time_zero_when_available_and_no_consumption():
    c = Clock()
    b = TokenBucket(10, 10, clock=c)
    assert b.wait_time(5) == 0.0
    assert b.tokens == pytest.approx(10.0)


def test_wait_time_then_allow():
    c = Clock()
    b = TokenBucket(4, 8, clock=c)
    assert b.allow(8)
    w = b.wait_time(2)
    assert w == pytest.approx(0.5)
    c.t += w
    assert b.allow(2)


def test_clock_going_backwards():
    c = Clock(50.0)
    b = TokenBucket(1, 5, clock=c)
    b.allow(5)
    c.t = 40.0
    assert b.tokens == pytest.approx(0.0)
    c.t = 41.0
    assert b.tokens == pytest.approx(0.0)
    c.t = 52.0
    assert b.tokens == pytest.approx(2.0)


def test_tokens_is_read_only():
    b = TokenBucket(1, 1, clock=Clock())
    with pytest.raises(AttributeError):
        b.tokens = 5


@pytest.mark.parametrize("rate, capacity", [(0, 5), (-1, 5), (1, 0), (1, -2)])
def test_invalid_construction(rate, capacity):
    with pytest.raises(ValueError):
        TokenBucket(rate, capacity, clock=Clock())


@pytest.mark.parametrize("cost", [0, -1, 5.5])
def test_invalid_cost(cost):
    b = TokenBucket(1, 5, clock=Clock())
    with pytest.raises(ValueError):
        b.allow(cost)
    with pytest.raises(ValueError):
        b.wait_time(cost)


def test_default_clock_works():
    b = TokenBucket(1000, 2)
    assert b.allow() and b.allow()
