from solution import parse_duration


def test_example_hours_minutes():
    assert parse_duration("1h30m") == 5400


def test_example_days_seconds_comma():
    assert parse_duration("2d, 15s") == 172815
