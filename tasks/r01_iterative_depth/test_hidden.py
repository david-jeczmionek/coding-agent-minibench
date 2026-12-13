import random

import pytest

from solution import max_depth


def original(tree):
    if isinstance(tree, list):
        return 1 + max((original(x) for x in tree), default=0)
    if isinstance(tree, dict):
        return 1 + max((original(v) for v in tree.values()), default=0)
    return 0


def test_example_mixed():
    assert max_depth([1, [2, {"a": [3]}], []]) == 4


def test_example_non_containers():
    assert (max_depth("text"), max_depth({}), max_depth((1, [2]))) == (0, 1, 0)


@pytest.mark.parametrize("tree", [
    None, 5, [], [[]], [[], [[]]], {"a": {"b": {}}}, {"k": [1, (2, [3])]}, [{"x": [[[]]]}, 1],
    {("tuple", "key"): [1]}, [set([1]), frozenset()], ["abc", [b"x"]],
])
def test_same_as_original(tree):
    assert max_depth(tree) == original(tree)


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
        assert max_depth(tree) == original(tree)


def test_deep_list():
    tree = []
    for _ in range(100_000):
        tree = [tree]
    assert max_depth(tree) == 100_001


def test_deep_dict_and_list_mix():
    tree = 1
    for i in range(100_000):
        tree = {"v": tree} if i % 2 else [tree, 0]
    assert max_depth(tree) == 100_000


def test_wide_structure():
    tree = [[i, {"a": [i]}] for i in range(200_000)]
    assert max_depth(tree) == 4
