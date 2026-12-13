import pytest

from solution import variance


def test_example_population():
    assert variance([2, 4, 4, 4, 5, 5, 7, 9], ddof=0) == pytest.approx(4.0)


def test_example_large_offset():
    assert variance([1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16]) == pytest.approx(30.0)
