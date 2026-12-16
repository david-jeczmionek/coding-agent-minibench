import contextlib
import random

import pytest

from solution import max_depth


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


def original(tree):
    if isinstance(tree, list):
        return 1 + max((original(x) for x in tree), default=0)
    if isinstance(tree, dict):
        return 1 + max((original(v) for v in tree.values()), default=0)
    return 0


def test_example_mixed():
    assert same(max_depth([1, [2, {"a": [3]}], []]), 4)


def test_example_non_containers():
    assert same((max_depth("text"), max_depth({}), max_depth((1, [2]))), (0, 1, 0))


@pytest.mark.parametrize("tree", [
    None, 5, [], [[]], [[], [[]]], {"a": {"b": {}}}, {"k": [1, (2, [3])]}, [{"x": [[[]]]}, 1],
    {("tuple", "key"): [1]}, [set([1]), frozenset()], ["abc", [b"x"]],
])
def test_same_as_original(tree):
    assert same(max_depth(tree), original(tree))


def _random_tree(rng, depth):
    if depth == 0 or rng.random() < 0.25:
        return rng.choice([0, "s", (1, 2), None])
    if rng.random() < 0.5:
        return [_random_tree(rng, depth - 1) for _ in range(rng.randint(0, 3))]
    return {f"k{i}": _random_tree(rng, depth - 1) for i in range(rng.randint(0, 3))}


def test_random_structures():
    rng = random.Random(9)
    for _ in range(300):
        tree = _random_tree(rng, 8)
        assert same(max_depth(tree), original(tree))


def test_deep_list():
    tree = []
    for _ in range(100_000):
        tree = [tree]
    assert same(max_depth(tree), 100_001)


def test_deep_dict_and_list_mix():
    tree = 1
    for i in range(100_000):
        tree = {"v": tree} if i % 2 else [tree, 0]
    assert same(max_depth(tree), 100_000)


def test_wide_structure():
    tree = [[i, {"a": [i]}] for i in range(200_000)]
    assert same(max_depth(tree), 4)
