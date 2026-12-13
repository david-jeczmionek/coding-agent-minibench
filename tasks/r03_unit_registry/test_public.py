import pytest

from solution import convert, register_unit, to_metres


def test_example():
    register_unit("nmi", 1852)
    assert to_metres(2, "nmi") == pytest.approx(3704)
    assert convert(1, "nmi", "km") == pytest.approx(1.852)
