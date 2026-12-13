from solution import choose_scenes


def test_example_single_big_scene():
    assert choose_scenes({1, 2, 3, 4, 5}, {"A": {1, 2, 3}, "B": {3, 4}, "C": {4, 5}, "D": {1, 2, 3, 4, 5, 6, 7}}) == ["D"]


def test_example_footprint_tie_break():
    assert choose_scenes({1, 2, 3, 4, 5, 6}, {"A": {1, 2, 3}, "B": {4, 5, 6, 7}, "C": {3, 4}}) == ["A", "B"]
