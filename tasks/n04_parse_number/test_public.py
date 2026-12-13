import pytest

from solution import parse_number


def test_example_de():
    assert parse_number("1.234,5", "de") == pytest.approx(1234.5)


def test_example_percent():
    assert parse_number("-12.5%", "en") == pytest.approx(-0.125)
