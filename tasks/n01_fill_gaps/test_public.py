from solution import fill_gaps


def test_example_long_gap_kept():
    assert fill_gaps([1.0, None, 3.0, None, None, None, 7.0], max_gap=2) == [1.0, 2.0, 3.0, None, None, None, 7.0]


def test_example_edge_gap_kept():
    assert fill_gaps([None, 2.0, None, 4.0], max_gap=1) == [None, 2.0, 3.0, 4.0]
