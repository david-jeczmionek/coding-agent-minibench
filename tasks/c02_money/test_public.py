from solution import Money


def test_example_allocate():
    assert [str(p) for p in Money("100.00", "CHF").allocate([1, 1, 1])] == ["CHF 33.34", "CHF 33.33", "CHF 33.33"]


def test_example_rounding_and_add():
    assert str(Money("0.125", "EUR") + Money(2, "EUR")) == "EUR 2.12"
