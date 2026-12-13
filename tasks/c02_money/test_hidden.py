from decimal import Decimal

import pytest

from solution import Money


def test_example_allocate():
    assert [str(p) for p in Money("100.00", "CHF").allocate([1, 1, 1])] == ["CHF 33.34", "CHF 33.33", "CHF 33.33"]


def test_example_rounding_and_add():
    assert str(Money("0.125", "EUR") + Money(2, "EUR")) == "EUR 2.12"


@pytest.mark.parametrize("amount, expected", [
    ("0.125", "0.12"), ("0.135", "0.14"), ("1.005", "1.00"), ("2", "2.00"), (Decimal("3.14159"), "3.14"), (7, "7.00"),
])
def test_half_even_rounding(amount, expected):
    m = Money(amount, "USD")
    assert m.amount == Decimal(expected) and str(m.amount) == expected and isinstance(m.amount, Decimal)


def test_float_rejected():
    with pytest.raises(TypeError):
        Money(1.5, "EUR")


@pytest.mark.parametrize("cur", ["eur", "EU", "EURO", "", "E1R"])
def test_bad_currency(cur):
    with pytest.raises(ValueError):
        Money(1, cur)


def test_immutable():
    m = Money(1, "EUR")
    with pytest.raises(AttributeError):
        m.amount = Decimal("2")
    with pytest.raises(AttributeError):
        m.currency = "CHF"
    with pytest.raises(AttributeError):
        m.extra = 1


def test_equality_and_hash():
    assert Money("1.0", "EUR") == Money(1, "EUR")
    assert Money(1, "EUR") != Money(1, "CHF")
    assert len({Money("1.00", "EUR"), Money(1, "EUR"), Money(2, "EUR")}) == 2


def test_add_sub_neg():
    a, b = Money("10.50", "CHF"), Money("0.75", "CHF")
    assert a - b == Money("9.75", "CHF") and -b == Money("-0.75", "CHF") and str(b - a) == "CHF -9.75"


def test_currency_mismatch_and_type_errors():
    with pytest.raises(ValueError):
        Money(1, "EUR") + Money(1, "CHF")
    with pytest.raises(TypeError):
        Money(1, "EUR") + 5


def test_multiply():
    assert Money("0.25", "EUR") * Decimal("0.5") == Money("0.12", "EUR")
    assert Money("1.10", "EUR") * 3 == Money("3.30", "EUR")
    with pytest.raises(TypeError):
        Money(1, "EUR") * 1.5
    with pytest.raises(TypeError):
        Money(1, "EUR") * Money(2, "EUR")


def test_allocate_sums_exactly():
    m = Money("1000.07", "EUR")
    parts = m.allocate([3, 7, 11, 13])
    assert sum((p.amount for p in parts), Decimal(0)) == m.amount
    assert all(p.currency == "EUR" for p in parts)


def test_allocate_largest_remainder():
    # 0.10 in ratio 1:1:1:1 -> 2.5 cents each: floors 2, remainders equal -> first two get a cent
    assert [str(p) for p in Money("0.10", "EUR").allocate([1, 1, 1, 1])] == ["EUR 0.03", "EUR 0.03", "EUR 0.02", "EUR 0.02"]
    # 1.00 in ratio 1:2 -> 33.33 / 66.67: the larger remainder (0.67) wins the cent
    assert [str(p) for p in Money("1.00", "EUR").allocate([1, 2])] == ["EUR 0.33", "EUR 0.67"]


def test_allocate_zero_ratio_and_negative_amount():
    assert [str(p) for p in Money("5.00", "EUR").allocate([0, 1])] == ["EUR 0.00", "EUR 5.00"]
    assert [str(p) for p in Money("-1.00", "EUR").allocate([1, 1, 1])] == ["EUR -0.34", "EUR -0.33", "EUR -0.33"]


@pytest.mark.parametrize("ratios", [[], [0, 0], [1, -1]])
def test_allocate_invalid(ratios):
    with pytest.raises(ValueError):
        Money(1, "EUR").allocate(ratios)


def test_str_formats():
    assert str(Money("1234.5", "CHF")) == "CHF 1234.50"
    assert str(Money("-0.05", "CHF")) == "CHF -0.05"
    assert str(Money("-0.001", "EUR")) == "EUR 0.00"
