import contextlib
from decimal import Decimal

import pytest

from solution import Money


def same(result, expected):
    """`result == expected`, and `result` has the expected type at every level, so an object that
    compares equal to anything fails. int and float count as one type, and so do set and
    frozenset; True and False must be bools and None must be None."""
    shape = expected
    if type(expected).__module__.startswith("_pytest"):  # pytest.approx(...)
        shape = expected.expected
    return _types_match(result, shape) and result == expected


def _types_match(result, expected):
    if isinstance(expected, bool) or expected is None:
        return result is expected
    for family in ((int, float), (set, frozenset)):
        if isinstance(expected, family):
            return isinstance(result, family) and not isinstance(result, bool)
    if not isinstance(result, type(expected)):
        return False
    if isinstance(expected, dict):
        return result.keys() == expected.keys() and all(
            _types_match(result[k], v) for k, v in expected.items()
        )
    if isinstance(expected, (list, tuple)):
        return len(result) == len(expected) and all(map(_types_match, result, expected))
    return True


_USUAL_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError)


@contextlib.contextmanager
def raises_only(expected, match=None):
    """pytest.raises(expected), and the exception is not also an unrelated usual error: one class
    that inherits from all of them would pass every pytest.raises."""
    with pytest.raises(expected, match=match) as info:
        yield info
    unrelated = tuple(
        e for e in _USUAL_ERRORS if not issubclass(e, expected) and not issubclass(expected, e)
    )
    assert not isinstance(info.value, unrelated), f"{type(info.value).__name__} is too many things"


def test_example_allocate():
    assert same([str(p) for p in Money("100.00", "CHF").allocate([1, 1, 1])], ["CHF 33.34", "CHF 33.33", "CHF 33.33"])


def test_example_rounding_and_add():
    assert same(str(Money("0.125", "EUR") + Money(2, "EUR")), "EUR 2.12")


@pytest.mark.parametrize("amount, expected", [
    ("0.125", "0.12"), ("0.135", "0.14"), ("1.005", "1.00"), ("2", "2.00"), (Decimal("3.14159"), "3.14"), (7, "7.00"),
])
def test_half_even_rounding(amount, expected):
    m = Money(amount, "USD")
    assert same(m.amount, Decimal(expected)) and same(str(m.amount), expected) and isinstance(m.amount, Decimal)


def test_float_rejected():
    with raises_only(TypeError):
        Money(1.5, "EUR")


@pytest.mark.parametrize("cur", ["eur", "EU", "EURO", "", "E1R"])
def test_bad_currency(cur):
    with raises_only(ValueError):
        Money(1, cur)


def test_immutable():
    m = Money(1, "EUR")
    with raises_only(AttributeError):
        m.amount = Decimal("2")
    with raises_only(AttributeError):
        m.currency = "CHF"
    with raises_only(AttributeError):
        m.extra = 1


def test_equality_and_hash():
    assert same(Money("1.0", "EUR"), Money(1, "EUR"))
    assert Money(1, "EUR") != Money(1, "CHF")
    assert same(len({Money("1.00", "EUR"), Money(1, "EUR"), Money(2, "EUR")}), 2)


def test_add_sub_neg():
    a, b = Money("10.50", "CHF"), Money("0.75", "CHF")
    assert same(a - b, Money("9.75", "CHF")) and same(-b, Money("-0.75", "CHF")) and same(str(b - a), "CHF -9.75")


def test_currency_mismatch_and_type_errors():
    with raises_only(ValueError):
        Money(1, "EUR") + Money(1, "CHF")
    with raises_only(TypeError):
        Money(1, "EUR") + 5


def test_multiply():
    assert same(Money("0.25", "EUR") * Decimal("0.5"), Money("0.12", "EUR"))
    assert same(Money("1.10", "EUR") * 3, Money("3.30", "EUR"))
    with raises_only(TypeError):
        Money(1, "EUR") * 1.5
    with raises_only(TypeError):
        Money(1, "EUR") * Money(2, "EUR")


def test_allocate_sums_exactly():
    m = Money("1000.07", "EUR")
    parts = m.allocate([3, 7, 11, 13])
    assert same(sum((p.amount for p in parts), Decimal(0)), m.amount)
    assert all(same(p.currency, "EUR") for p in parts)


def test_allocate_largest_remainder():
    # 0.10 in ratio 1:1:1:1 -> 2.5 cents each: floors 2, remainders equal -> first two get a cent
    assert same([str(p) for p in Money("0.10", "EUR").allocate([1, 1, 1, 1])], ["EUR 0.03", "EUR 0.03", "EUR 0.02", "EUR 0.02"])
    # 1.00 in ratio 1:2 -> 33.33 / 66.67: the larger remainder (0.67) wins the cent
    assert same([str(p) for p in Money("1.00", "EUR").allocate([1, 2])], ["EUR 0.33", "EUR 0.67"])


def test_allocate_zero_ratio_and_negative_amount():
    assert same([str(p) for p in Money("5.00", "EUR").allocate([0, 1])], ["EUR 0.00", "EUR 5.00"])
    assert same([str(p) for p in Money("-1.00", "EUR").allocate([1, 1, 1])], ["EUR -0.34", "EUR -0.33", "EUR -0.33"])


@pytest.mark.parametrize("ratios", [[], [0, 0], [1, -1]])
def test_allocate_invalid(ratios):
    with raises_only(ValueError):
        Money(1, "EUR").allocate(ratios)


def test_str_formats():
    assert same(str(Money("1234.5", "CHF")), "CHF 1234.50")
    assert same(str(Money("-0.05", "CHF")), "CHF -0.05")
    assert same(str(Money("-0.001", "EUR")), "EUR 0.00")
