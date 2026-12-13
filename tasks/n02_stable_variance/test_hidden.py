import pytest

from solution import variance


def test_example_population():
    assert variance([2, 4, 4, 4, 5, 5, 7, 9], ddof=0) == pytest.approx(4.0)


def test_example_large_offset():
    assert variance([1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16]) == pytest.approx(30.0)


def test_sample_variance_default_ddof():
    assert variance([2, 4, 4, 4, 5, 5, 7, 9]) == pytest.approx(32 / 7)


def test_very_large_offset_many_values():
    values = [1e12 + i for i in range(1000)]
    assert variance(values, ddof=0) == pytest.approx((1000 ** 2 - 1) / 12, rel=1e-9)


def test_tiny_spread_around_big_mean():
    values = [1e8 + 0.1, 1e8 + 0.2, 1e8 + 0.3]
    assert variance(values) == pytest.approx(0.01, rel=1e-6)


def test_generator_consumed_once():
    gen = (x for x in [1.0, 2.0, 3.0, 4.0])
    assert variance(gen) == pytest.approx(5 / 3)


def test_not_enough_values():
    assert variance([]) is None
    assert variance([5.0]) is None
    assert variance([5.0], ddof=0) == 0.0
    assert variance([1, 2], ddof=2) is None


def test_constant_values():
    assert variance([3.0] * 50) == pytest.approx(0.0, abs=1e-12)


def test_ints_and_negative():
    assert variance([-1, 1]) == pytest.approx(2.0)


@pytest.mark.parametrize("bad", [float("nan"), float("inf"), float("-inf")])
def test_non_finite(bad):
    with pytest.raises(ValueError):
        variance([1.0, bad, 2.0])


def test_returns_float():
    assert isinstance(variance([1, 2, 3]), float)
