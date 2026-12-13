import random

import pytest

from solution import apply_script, edit_script


def _apply(a, script):
    """The test's own interpreter, so a wrong apply_script cannot hide a wrong edit_script."""
    out, i = [], 0
    for op, x in script:
        if op == "insert":
            out.append(x)
        else:
            assert op in ("keep", "delete") and i < len(a) and a[i] == x, (op, x, i)
            if op == "keep":
                out.append(x)
            i += 1
    assert i == len(a), "items of a left over"
    return out


def _lcs(a, b):
    prev = [0] * (len(b) + 1)
    for x in a:
        cur = [0]
        for j, y in enumerate(b):
            cur.append(prev[j] + 1 if x == y else max(prev[j + 1], cur[j]))
        prev = cur
    return prev[-1]


def check(a, b):
    script = edit_script(list(a), list(b))
    assert all(isinstance(s, tuple) and len(s) == 2 for s in script)
    assert _apply(list(a), script) == list(b)
    assert sum(op != "keep" for op, _ in script) == len(a) + len(b) - 2 * _lcs(a, b)


def test_example_apply():
    assert apply_script(list("abc"), [("keep", "a"), ("delete", "b"), ("keep", "c"), ("insert", "d")]) == ["a", "c", "d"]


def test_example_kitten():
    check("kitten", "sitting")


@pytest.mark.parametrize("a, b", [("", ""), ("", "abc"), ("abc", ""), ("same", "same"), ("abc", "cba"),
                                  ("aaaa", "aa"), ("xaxbx", "abab")])
def test_edge_cases(a, b):
    check(a, b)


def test_non_string_items():
    check([1, 2, (3, 4), None], [None, 1, (3, 4), 5])


def test_random_small_alphabet():
    rng = random.Random(7)
    for _ in range(150):
        a = [rng.choice("abc") for _ in range(rng.randint(0, 25))]
        b = [rng.choice("abc") for _ in range(rng.randint(0, 25))]
        check(a, b)


def test_long_lists():
    rng = random.Random(11)
    a = [rng.randint(0, 20) for _ in range(400)]
    b = [rng.randint(0, 20) for _ in range(400)]
    check(a, b)


@pytest.mark.parametrize("script", [
    [("keep", "x")],
    [("delete", "a"), ("delete", "b")],
    [("keep", "a"), ("keep", "a")],
    [("replace", "a")],
    [],
])
def test_apply_rejects_mismatch(script):
    with pytest.raises(ValueError):
        apply_script(["a"], script)


def test_apply_only_inserts_on_empty():
    assert apply_script([], [("insert", 1), ("insert", 2)]) == [1, 2]
