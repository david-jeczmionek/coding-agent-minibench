from solution import detect_events

SERIES = [0, 5, 6, 0, 7, 0, 0, 8]


def test_example_plain():
    assert detect_events(SERIES, threshold=4) == [(1, 2), (4, 4), (7, 7)]


def test_example_merge_and_min_length():
    assert detect_events(SERIES, threshold=4, max_gap=1, min_length=3) == [(1, 4)]


def test_empty_and_all_missing():
    assert detect_events([], 0) == []
    assert detect_events([None, None], 0) == []


def test_equal_to_threshold_is_not_exceedance():
    assert detect_events([1, 2, 2, 3], threshold=2) == [(3, 3)]


def test_missing_sample_breaks_run_and_blocks_merge():
    assert detect_events([5, None, 5], threshold=1, max_gap=3) == [(0, 0), (2, 2)]
    assert detect_events([5, 0, None, 5], threshold=1, max_gap=3) == [(0, 0), (3, 3)]


def test_event_at_the_end():
    assert detect_events([0, 0, 9, 9], threshold=1) == [(2, 3)]


def test_chained_merges():
    assert detect_events([5, 0, 5, 0, 5, 0, 0, 5], threshold=1, max_gap=1) == [(0, 4), (7, 7)]


def test_large_gap_merges_everything_present():
    assert detect_events([5, 0, 0, 0, 5, 0, 5], threshold=1, max_gap=10) == [(0, 6)]


def test_min_length_after_merge():
    assert detect_events([5, 0, 5, 0, 0, 5, 5], threshold=1, max_gap=1, min_length=3) == [(0, 2)]
    assert detect_events([5, 5, 0, 5], threshold=1, min_length=3) == []


def test_negative_threshold_and_floats():
    assert detect_events([-1.5, -0.5, None, -0.2, -3.0], threshold=-1.0) == [(1, 1), (3, 3)]


def test_returns_tuples():
    out = detect_events([5], 1)
    assert out == [(0, 0)] and isinstance(out[0], tuple)


def test_long_series():
    values = ([0] * 3 + [10] * 2) * 20000
    out = detect_events(values, threshold=5)
    assert len(out) == 20000 and out[0] == (3, 4) and out[-1] == (99998, 99999)
