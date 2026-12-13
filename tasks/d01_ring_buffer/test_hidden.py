import pytest

from solution import RingBuffer


def test_example():
    b = RingBuffer(3)
    for x in [1, 2, 3, 4]:
        b.append(x)
    assert (list(b), b[0], b[-1], len(b), b.full) == ([2, 3, 4], 2, 4, 3, True)


def test_not_full_until_capacity():
    b = RingBuffer(3)
    assert len(b) == 0 and not b.full and list(b) == []
    b.append("a")
    b.append("b")
    assert len(b) == 2 and not b.full and list(b) == ["a", "b"] and b[-1] == "b" and b[-2] == "a"


def test_many_wraps():
    b = RingBuffer(4)
    for x in range(1003):
        b.append(x)
    assert list(b) == [999, 1000, 1001, 1002]
    assert [b[i] for i in range(4)] == [999, 1000, 1001, 1002]
    assert [b[-i] for i in range(1, 5)] == [1002, 1001, 1000, 999]


def test_capacity_one():
    b = RingBuffer(1)
    b.append(1)
    b.append(2)
    assert list(b) == [2] and b[0] == 2 and b[-1] == 2 and b.full


@pytest.mark.parametrize("i", [3, -4, 100])
def test_index_errors(i):
    b = RingBuffer(5)
    for x in range(3):
        b.append(x)
    with pytest.raises(IndexError):
        b[i]


def test_index_error_when_empty():
    with pytest.raises(IndexError):
        RingBuffer(2)[0]


def test_clear():
    b = RingBuffer(2)
    for x in "abc":
        b.append(x)
    b.clear()
    assert len(b) == 0 and list(b) == [] and not b.full
    b.append("z")
    assert list(b) == ["z"]


def test_stores_none_items():
    b = RingBuffer(2)
    b.append(None)
    assert len(b) == 1 and list(b) == [None]


def test_full_is_read_only_property():
    b = RingBuffer(1)
    with pytest.raises(AttributeError):
        b.full = True


@pytest.mark.parametrize("capacity", [0, -1])
def test_invalid_capacity(capacity):
    with pytest.raises(ValueError):
        RingBuffer(capacity)


def test_iteration_is_repeatable():
    b = RingBuffer(3)
    for x in range(5):
        b.append(x)
    assert list(b) == list(b) == [2, 3, 4]
