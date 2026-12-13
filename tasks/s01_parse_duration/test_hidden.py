import pytest

from solution import parse_duration


def test_example_hours_minutes():
    assert parse_duration("1h30m") == 5400


def test_example_days_seconds_comma():
    assert parse_duration("2d, 15s") == 172815


@pytest.mark.parametrize("text, expected", [
    ("45s", 45), ("  45s  ", 45), ("0s", 0), ("1d1h1m1s", 90061), ("1d 1h 1m 1s", 90061),
    ("1H30M", 5400), ("100000s", 100000), ("3m,5s", 185), ("2d 0h", 172800),
])
def test_valid(text, expected):
    assert parse_duration(text) == expected


@pytest.mark.parametrize("text", [
    "", "   ", "90", "1h30", "1 h", "1.5h", "-1h", "10x", "h", "1m1h", "1h1h", "1hm", "1s2m", "1w",
])
def test_invalid(text):
    with pytest.raises(ValueError):
        parse_duration(text)
