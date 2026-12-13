import math

import pytest

from solution import fill_gaps

NAN = float("nan")


def test_example_long_gap_kept():
    assert fill_gaps([1.0, None, 3.0, None, None, None, 7.0], max_gap=2) == [1.0, 2.0, 3.0, None, None, None, 7.0]


def test_example_edge_gap_kept():
    assert fill_gaps([None, 2.0, None, 4.0], max_gap=1) == [None, 2.0, 3.0, 4.0]


def test_exact_fractions():
    assert fill_gaps([0.0, None, None, None, 1.0], 3) == [0.0, 0.25, 0.5, 0.75, 1.0]


def test_gap_equal_to_max_is_filled():
    assert fill_gaps([10, None, None, 40], 2) == [10, 20.0, 30.0, 40]


def test_nan_is_missing():
    out = fill_gaps([1.0, NAN, 3.0, NAN], 5)
    assert out == [1.0, 2.0, 3.0, None]


def test_nan_becomes_none_when_not_filled():
    out = fill_gaps([NAN, 1.0, NAN, NAN, 2.0], 1)
    assert out[0] is None and out[2] is None and out[3] is None


def test_max_gap_zero_changes_nothing():
    assert fill_gaps([1.0, None, 2.0], 0) == [1.0, None, 2.0]


def test_empty_and_all_missing():
    assert fill_gaps([], 3) == []
    assert fill_gaps([None, None, None], 3) == [None, None, None]


def test_negative_and_decreasing():
    out = fill_gaps([-2.0, None, -8.0], 1)
    assert out == [-2.0, -5.0, -8.0]


def test_filled_values_are_floats():
    out = fill_gaps([1, None, 2], 1)
    assert out == [1, 1.5, 2] and isinstance(out[1], float)
    out = fill_gaps([1, None, 3], 1)
    assert out[1] == 2.0 and isinstance(out[1], float)


def test_present_values_unchanged_types():
    out = fill_gaps([1, 2, 3], 1)
    assert out == [1, 2, 3] and all(isinstance(v, int) for v in out)


def test_input_not_modified():
    data = [1.0, None, 3.0, NAN]
    fill_gaps(data, 2)
    assert data[1] is None and math.isnan(data[3]) and len(data) == 4


def test_several_gaps():
    data = [0.0, None, 2.0, 2.0, None, None, 5.0, None, None, None, None, 0.0]
    assert fill_gaps(data, 3) == [0.0, 1.0, 2.0, 2.0, 3.0, 4.0, 5.0, None, None, None, None, 0.0]


def test_negative_max_gap():
    with pytest.raises(ValueError):
        fill_gaps([1.0], -1)
