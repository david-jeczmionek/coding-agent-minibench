import contextlib
import pytest

from solution import choose_scenes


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


def test_example_single_big_scene():
    assert same(choose_scenes({1, 2, 3, 4, 5}, {"A": {1, 2, 3}, "B": {3, 4}, "C": {4, 5}, "D": {1, 2, 3, 4, 5, 6, 7}}), ["D"])


def test_example_footprint_tie_break():
    assert same(choose_scenes({1, 2, 3, 4, 5, 6}, {"A": {1, 2, 3}, "B": {4, 5, 6, 7}, "C": {3, 4}}), ["A", "B"])


def test_empty_target():
    assert same(choose_scenes(set(), {"A": {1}}), [])
    assert same(choose_scenes(set(), {}), [])


def test_name_tie_break():
    assert same(choose_scenes({1, 2}, {"b": {1, 2}, "a": {1, 2}}), ["a"])


def test_counts_only_target_cells():
    # X has more cells, but only one of them is in the target
    assert same(choose_scenes({1, 2}, {"X": {1, 10, 11, 12}, "Y": {1, 2}}), ["Y"])


def test_greedy_order_and_stop():
    scenes = {"A": {1, 2, 3, 4}, "B": {4, 5}, "C": {5, 6}, "D": {6}}
    assert same(choose_scenes({1, 2, 3, 4, 5, 6}, scenes), ["A", "C"])


def test_useless_scene_never_picked():
    assert same(choose_scenes({1, 2, 3}, {"A": {1}, "B": {2}, "C": {3}, "Z": {99}}), ["A", "B", "C"])


def test_impossible_reports_smallest_missing_cell():
    with raises_only(ValueError, match=r"\b4\b"):
        choose_scenes({1, 4, 9}, {"A": {1}})


def test_input_not_mutated():
    target, scenes = {1, 2, 3}, {"A": {1, 2}, "B": {3}}
    choose_scenes(target, scenes)
    assert same(target, {1, 2, 3}) and same(scenes, {"A": {1, 2}, "B": {3}})


def test_many_scenes():
    scenes = {f"s{i:03d}": set(range(i, i + 10)) for i in range(0, 1000, 5)}
    out = choose_scenes(set(range(1000)), scenes)
    covered = set().union(*(scenes[s] for s in out))
    assert set(range(1000)) <= covered and same(len(out), len(set(out)))
    assert same(out[0], "s000")
