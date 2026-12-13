import random

import pytest

from solution import TaskQueue


def test_example():
    q = TaskQueue()
    q.push("tile-7", 3)
    q.push("tile-2", 1)
    q.push("tile-9", 3)
    q.push("tile-7", 0)
    assert [q.pop() for _ in range(3)] == ["tile-7", "tile-2", "tile-9"]


def test_fifo_among_equal_priorities():
    q = TaskQueue()
    for t in "dcab":
        q.push(t, 5)
    assert [q.pop() for _ in range(4)] == list("dcab")


def test_update_moves_to_back_of_ties():
    q = TaskQueue()
    q.push("a", 1)
    q.push("b", 1)
    q.push("a", 1)
    assert len(q) == 2
    assert [q.pop(), q.pop()] == ["b", "a"]


def test_raising_priority():
    q = TaskQueue()
    q.push("a", 1)
    q.push("b", 2)
    q.push("a", 3)
    assert q.priority("a") == 3 and q.pop() == "b" and q.pop() == "a"


def test_remove_and_contains():
    q = TaskQueue()
    q.push("x", 1)
    q.push("y", 2)
    q.remove("x")
    assert "x" not in q and "y" in q and len(q) == 1 and q.peek() == "y"
    with pytest.raises(KeyError):
        q.remove("x")
    with pytest.raises(KeyError):
        q.priority("x")


def test_peek_does_not_remove():
    q = TaskQueue()
    q.push("only", 0)
    assert q.peek() == "only" and q.peek() == "only" and len(q) == 1


def test_empty_errors():
    q = TaskQueue()
    with pytest.raises(IndexError):
        q.pop()
    with pytest.raises(IndexError):
        q.peek()
    q.push(1, 1)
    q.remove(1)
    with pytest.raises(IndexError):
        q.pop()


def test_tasks_of_mixed_types_never_compared():
    q = TaskQueue()
    q.push("a", 1)
    q.push(2, 1)
    q.push(("t", 3), 1)
    q.push(None, 1)
    assert [q.pop() for _ in range(4)] == ["a", 2, ("t", 3), None]


def test_float_priorities():
    q = TaskQueue()
    q.push("a", 0.5)
    q.push("b", -1.25)
    assert q.pop() == "b"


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
            assert q.pop() == best
            del model[best]
        assert len(q) == len(model)


def test_large_queue_is_fast():
    q = TaskQueue()
    n = 200_000
    for i in range(n):
        q.push(i, (i * 7919) % 1000)
    for i in range(0, n, 2):
        q.push(i, -1)
    first = [q.pop() for _ in range(5)]
    assert first == [0, 2, 4, 6, 8] and len(q) == n - 5
