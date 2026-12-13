from solution import detect_events

SERIES = [0, 5, 6, 0, 7, 0, 0, 8]


def test_example_plain():
    assert detect_events(SERIES, threshold=4) == [(1, 2), (4, 4), (7, 7)]


def test_example_merge_and_min_length():
    assert detect_events(SERIES, threshold=4, max_gap=1, min_length=3) == [(1, 4)]
