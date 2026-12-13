import pytest

from solution import TokenBucket


def test_example():
    now = [0.0]
    b = TokenBucket(rate=2, capacity=5, clock=lambda: now[0])
    assert [b.allow() for _ in range(6)] == [True, True, True, True, True, False]
    now[0] = 1.0
    assert b.tokens == pytest.approx(2.0)
    assert b.wait_time(3) == pytest.approx(0.5)
