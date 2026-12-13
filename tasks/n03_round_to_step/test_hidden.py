import pytest

from solution import round_to_step


def test_example_tie_to_even_multiple():
    assert round_to_step(1.125, "0.05") == "1.10"


def test_example_float_as_written():
    assert round_to_step(2.675, "0.01") == "2.68"


@pytest.mark.parametrize("value, step, expected", [
    ("2.5", "1", "2"), ("3.5", "1", "4"), ("-2.5", "1", "-2"), ("0.125", "0.25", "0.00"),
    ("0.375", "0.25", "0.50"), (125, "10", "120"), (135, "10", "140"), ("1.175", "0.05", "1.20"),
])
def test_ties_go_to_even_k(value, step, expected):
    assert round_to_step(value, step) == expected


@pytest.mark.parametrize("value, step, expected", [
    (1.13, "0.05", "1.15"), (1.12, "0.05", "1.10"), (0.1 + 0.2, "0.1", "0.3"), (7, "0.5", "7.0"),
    ("123456789.125", "0.01", "123456789.12"), ("  4.2  ", "1", "4"), (99.99, "0.25", "100.00"),
])
def test_nearest(value, step, expected):
    assert round_to_step(value, step) == expected


def test_places_follow_step_as_written():
    assert round_to_step(1, "0.050") == "1.000"
    assert round_to_step("1.04", "0.1") == "1.0"


def test_no_negative_zero():
    assert round_to_step(-0.01, "0.1") == "0.0"
    assert round_to_step("-0.4", "1") == "0"


def test_negative_values():
    assert round_to_step(-1.13, "0.05") == "-1.15"


@pytest.mark.parametrize("value, step", [
    (1, "0"), (1, "-0.5"), ("abc", "1"), (1, "x"), (float("nan"), "1"), (float("inf"), "1"), (1, "inf"),
])
def test_invalid(value, step):
    with pytest.raises(ValueError):
        round_to_step(value, step)
