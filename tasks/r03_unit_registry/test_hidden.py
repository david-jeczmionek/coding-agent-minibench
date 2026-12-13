import pytest

from solution import convert, register_unit, to_metres


def test_example():
    register_unit("nmi", 1852)
    assert to_metres(2, "nmi") == pytest.approx(3704)
    assert convert(1, "nmi", "km") == pytest.approx(1.852)


@pytest.mark.parametrize("value, unit, expected", [
    (5, "m", 5), (2, "km", 2000), (250, "cm", 2.5), (1, "mi", 1609.344), (10, "ft", 3.048), (0, "km", 0), (-3, "cm", -0.03),
])
def test_original_units(value, unit, expected):
    assert to_metres(value, unit) == pytest.approx(expected, rel=1e-12)


def test_unknown_unit_message():
    with pytest.raises(ValueError, match="furlong"):
        to_metres(1, "furlong")


def test_case_sensitive():
    with pytest.raises(ValueError):
        to_metres(1, "KM")


def test_register_and_replace():
    register_unit("league", 4828.032)
    assert to_metres(1, "league") == pytest.approx(4828.032)
    register_unit("league", 5556)
    assert to_metres(1, "league") == pytest.approx(5556)


def test_register_existing_unit_overrides():
    register_unit("ft", 0.3048006)
    try:
        assert to_metres(1, "ft") == pytest.approx(0.3048006)
    finally:
        register_unit("ft", 0.3048)


@pytest.mark.parametrize("name, factor", [("m", 2), ("x", 0), ("y", -1)])
def test_register_invalid(name, factor):
    with pytest.raises(ValueError):
        register_unit(name, factor)
    assert to_metres(1, "m") == 1


def test_convert_between_units():
    assert convert(1, "mi", "km") == pytest.approx(1.609344)
    assert convert(3.048, "m", "ft") == pytest.approx(10)
    assert convert(7, "cm", "cm") == pytest.approx(7)


def test_convert_unknown():
    with pytest.raises(ValueError):
        convert(1, "km", "parsec")
    with pytest.raises(ValueError):
        convert(1, "parsec", "km")
