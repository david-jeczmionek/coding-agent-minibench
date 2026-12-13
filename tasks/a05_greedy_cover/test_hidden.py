import pytest

from solution import choose_scenes


def test_example_single_big_scene():
    assert choose_scenes({1, 2, 3, 4, 5}, {"A": {1, 2, 3}, "B": {3, 4}, "C": {4, 5}, "D": {1, 2, 3, 4, 5, 6, 7}}) == ["D"]


def test_example_footprint_tie_break():
    assert choose_scenes({1, 2, 3, 4, 5, 6}, {"A": {1, 2, 3}, "B": {4, 5, 6, 7}, "C": {3, 4}}) == ["A", "B"]


def test_empty_target():
    assert choose_scenes(set(), {"A": {1}}) == []
    assert choose_scenes(set(), {}) == []


def test_name_tie_break():
    assert choose_scenes({1, 2}, {"b": {1, 2}, "a": {1, 2}}) == ["a"]


def test_counts_only_target_cells():
    # X has more cells, but only one of them is in the target
    assert choose_scenes({1, 2}, {"X": {1, 10, 11, 12}, "Y": {1, 2}}) == ["Y"]


def test_greedy_order_and_stop():
    scenes = {"A": {1, 2, 3, 4}, "B": {4, 5}, "C": {5, 6}, "D": {6}}
    assert choose_scenes({1, 2, 3, 4, 5, 6}, scenes) == ["A", "C"]


def test_useless_scene_never_picked():
    assert choose_scenes({1, 2, 3}, {"A": {1}, "B": {2}, "C": {3}, "Z": {99}}) == ["A", "B", "C"]


def test_impossible_reports_smallest_missing_cell():
    with pytest.raises(ValueError, match=r"\b4\b"):
        choose_scenes({1, 4, 9}, {"A": {1}})


def test_input_not_mutated():
    target, scenes = {1, 2, 3}, {"A": {1, 2}, "B": {3}}
    choose_scenes(target, scenes)
    assert target == {1, 2, 3} and scenes == {"A": {1, 2}, "B": {3}}


def test_many_scenes():
    scenes = {f"s{i:03d}": set(range(i, i + 10)) for i in range(0, 1000, 5)}
    out = choose_scenes(set(range(1000)), scenes)
    covered = set().union(*(scenes[s] for s in out))
    assert set(range(1000)) <= covered and len(out) == len(set(out))
    assert out[0] == "s000"
