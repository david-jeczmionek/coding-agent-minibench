import pytest

from solution import parse_number


def test_example_de():
    assert parse_number("1.234,5", "de") == pytest.approx(1234.5)


def test_example_percent():
    assert parse_number("-12.5%", "en") == pytest.approx(-0.125)


@pytest.mark.parametrize("text, locale, expected", [
    ("1,234.5", "en", 1234.5), ("1234567", "en", 1234567.0), ("1,234,567.25", "en", 1234567.25),
    ("1.234", "de", 1234.0), ("1,234", "de", 1.234), ("1.234", "en", 1.234), ("1,234", "en", 1234.0),
    ("1'234'567.25", "ch", 1234567.25), ("1 234,5", "fr", 1234.5), ("1 234,5", "fr", 1234.5),
    ("1 234 567", "fr", 1234567.0), ("+5", "en", 5.0), ("(5)", "en", -5.0),
    ("(1,234.50)", "en", -1234.5), ("  42  ", "de", 42.0), ("50%", "ch", 0.5), ("(12,5%)", "de", -0.125),
    ("0,05", "fr", 0.05), ("999", "fr", 999.0),
])
def test_valid(text, locale, expected):
    assert parse_number(text, locale) == pytest.approx(expected)


@pytest.mark.parametrize("text, locale", [
    ("1,23,456", "en"), ("12,34", "en"), ("1.2.3", "en"), ("1,234.5", "de"), ("1'234,5", "ch"),
    ("1,234.5", "fr"), ("", "en"), ("abc", "en"), (".5", "en"), ("5.", "en"), ("-(5)", "en"),
    ("1 234", "en"), ("1,2345", "en"), ("%5", "en"), ("5", "it"), ("--5", "en"), ("1,234 ", "xx"),
])
def test_invalid(text, locale):
    with pytest.raises(ValueError):
        parse_number(text, locale)


def test_returns_float():
    assert isinstance(parse_number("7", "en"), float)
