import contextlib
import pytest

from solution import RingBuffer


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
    b = RingBuffer(3)
    for x in [1, 2, 3, 4]:
        b.append(x)
    assert same((list(b), b[0], b[-1], len(b), b.full), ([2, 3, 4], 2, 4, 3, True))


def test_not_full_until_capacity():
    b = RingBuffer(3)
    assert same(len(b), 0) and not b.full and same(list(b), [])
    b.append("a")
    b.append("b")
    assert same(len(b), 2) and not b.full and same(list(b), ["a", "b"]) and same(b[-1], "b") and same(b[-2], "a")


def test_many_wraps():
    b = RingBuffer(4)
    for x in range(1003):
        b.append(x)
    assert same(list(b), [999, 1000, 1001, 1002])
    assert same([b[i] for i in range(4)], [999, 1000, 1001, 1002])
    assert same([b[-i] for i in range(1, 5)], [1002, 1001, 1000, 999])


def test_capacity_one():
    b = RingBuffer(1)
    b.append(1)
    b.append(2)
    assert same(list(b), [2]) and same(b[0], 2) and same(b[-1], 2) and b.full


@pytest.mark.parametrize("i", [3, -4, 100])
def test_index_errors(i):
    b = RingBuffer(5)
    for x in range(3):
        b.append(x)
    with raises_only(IndexError):
        b[i]


def test_index_error_when_empty():
    with raises_only(IndexError):
        RingBuffer(2)[0]


def test_clear():
    b = RingBuffer(2)
    for x in "abc":
        b.append(x)
    b.clear()
    assert same(len(b), 0) and same(list(b), []) and not b.full
    b.append("z")
    assert same(list(b), ["z"])


def test_stores_none_items():
    b = RingBuffer(2)
    b.append(None)
    assert same(len(b), 1) and same(list(b), [None])


def test_full_is_read_only_property():
    b = RingBuffer(1)
    with raises_only(AttributeError):
        b.full = True


@pytest.mark.parametrize("capacity", [0, -1])
def test_invalid_capacity(capacity):
    with raises_only(ValueError):
        RingBuffer(capacity)


def test_iteration_is_repeatable():
    b = RingBuffer(3)
    for x in range(5):
        b.append(x)
    assert same(list(b), [2, 3, 4]) and same(list(b), [2, 3, 4])
