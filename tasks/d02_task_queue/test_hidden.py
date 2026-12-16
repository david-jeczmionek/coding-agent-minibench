import contextlib
import random

import pytest

from solution import TaskQueue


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


def test_example():
    q = TaskQueue()
    q.push("tile-7", 3)
    q.push("tile-2", 1)
    q.push("tile-9", 3)
    q.push("tile-7", 0)
    assert same([q.pop() for _ in range(3)], ["tile-7", "tile-2", "tile-9"])


def test_fifo_among_equal_priorities():
    q = TaskQueue()
    for t in "dcab":
        q.push(t, 5)
    assert same([q.pop() for _ in range(4)], list("dcab"))


def test_update_moves_to_back_of_ties():
    q = TaskQueue()
    q.push("a", 1)
    q.push("b", 1)
    q.push("a", 1)
    assert same(len(q), 2)
    assert same([q.pop(), q.pop()], ["b", "a"])


def test_raising_priority():
    q = TaskQueue()
    q.push("a", 1)
    q.push("b", 2)
    q.push("a", 3)
    assert same(q.priority("a"), 3) and same(q.pop(), "b") and same(q.pop(), "a")


def test_remove_and_contains():
    q = TaskQueue()
    q.push("x", 1)
    q.push("y", 2)
    q.remove("x")
    assert "x" not in q and "y" in q and same(len(q), 1) and same(q.peek(), "y")
    with raises_only(KeyError):
        q.remove("x")
    with raises_only(KeyError):
        q.priority("x")


def test_peek_does_not_remove():
    q = TaskQueue()
    q.push("only", 0)
    assert same(q.peek(), "only") and same(q.peek(), "only") and same(len(q), 1)


def test_empty_errors():
    q = TaskQueue()
    with raises_only(IndexError):
        q.pop()
    with raises_only(IndexError):
        q.peek()
    q.push(1, 1)
    q.remove(1)
    with raises_only(IndexError):
        q.pop()


def test_tasks_of_mixed_types_never_compared():
    q = TaskQueue()
    q.push("a", 1)
    q.push(2, 1)
    q.push(("t", 3), 1)
    q.push(None, 1)
    assert same([q.pop() for _ in range(4)], ["a", 2, ("t", 3), None])


def test_float_priorities():
    q = TaskQueue()
    q.push("a", 0.5)
    q.push("b", -1.25)
    assert same(q.pop(), "b")


def test_random_against_model():
    rng = random.Random(3)
    q, model, clock = TaskQueue(), {}, 0
    for _ in range(3000):
        op = rng.random()
        task = rng.randint(0, 60)
        if op < 0.55:
            p = rng.randint(0, 9)
            q.push(task, p)
            model[task] = (p, clock)
            clock += 1
        elif op < 0.7 and task in model:
            q.remove(task)
            del model[task]
        elif model:
            best = min(model, key=lambda t: model[t])
            assert same(q.pop(), best)
            del model[best]
        assert same(len(q), len(model))


def test_large_queue_is_fast():
    q = TaskQueue()
    n = 200_000
    for i in range(n):
        q.push(i, (i * 7919) % 1000)
    for i in range(0, n, 2):
        q.push(i, -1)
    first = [q.pop() for _ in range(5)]
    assert same(first, [0, 2, 4, 6, 8]) and same(len(q), n - 5)
