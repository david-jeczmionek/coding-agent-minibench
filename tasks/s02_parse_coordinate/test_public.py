import pytest

from solution import parse_coordinate


def test_example_decimal():
    assert parse_coordinate("47.3769, 8.5417") == pytest.approx((47.3769, 8.5417), abs=1e-6)


def test_example_dms():
    assert parse_coordinate("33°51'35.9\"S 151°12'40.0\"E") == pytest.approx((-33.859972, 151.211111), abs=1e-6)
