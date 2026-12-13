from solution import TaskQueue


def test_example():
    q = TaskQueue()
    q.push("tile-7", 3)
    q.push("tile-2", 1)
    q.push("tile-9", 3)
    q.push("tile-7", 0)
    assert [q.pop() for _ in range(3)] == ["tile-7", "tile-2", "tile-9"]
