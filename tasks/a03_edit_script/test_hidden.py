import contextlib
import random

import pytest

from solution import apply_script, edit_script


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


def _apply(a, script):
    """The test's own interpreter, so a wrong apply_script cannot hide a wrong edit_script."""
    out, i = [], 0
    for op, x in script:
        if op == "insert":
            out.append(x)
        else:
            assert op in ("keep", "delete") and i < len(a) and same(a[i], x), (op, x, i)
            if op == "keep":
                out.append(x)
            i += 1
    assert same(i, len(a)), "items of a left over"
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
    assert all(isinstance(s, tuple) and same(len(s), 2) for s in script)
    assert same(_apply(list(a), script), list(b))
    assert same(sum(op != "keep" for op, _ in script), len(a) + len(b) - 2 * _lcs(a, b))


def test_example_apply():
    assert same(apply_script(list("abc"), [("keep", "a"), ("delete", "b"), ("keep", "c"), ("insert", "d")]), ["a", "c", "d"])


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
    with raises_only(ValueError):
        apply_script(["a"], script)


def test_apply_only_inserts_on_empty():
    assert same(apply_script([], [("insert", 1), ("insert", 2)]), [1, 2])
