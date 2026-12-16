import contextlib
import pytest

from solution import SparseVector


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
    v = SparseVector(5, {0: 2.0, 3: 1.5})
    w = SparseVector(5, {3: 2.0, 4: 1.0})
    assert same((v.dot(w), (v + w).items(), v.nnz), (3.0, [(0, 2.0), (3, 3.5), (4, 1.0)], 2))


def test_get_set_and_zero_removes():
    v = SparseVector(4)
    assert same(v[2], 0) and same(v.nnz, 0) and same(len(v), 4)
    v[2] = 7
    assert same(v[2], 7) and same(v.nnz, 1)
    v[2] = 0
    assert same(v.nnz, 0) and same(v.items(), [])


def test_zeros_in_constructor_not_stored():
    v = SparseVector(3, {0: 0, 1: 0.0, 2: 5})
    assert same(v.nnz, 1) and same(v.items(), [(2, 5)])


def test_items_sorted():
    assert same(SparseVector(10, {9: 1, 2: 3, 5: 4}).items(), [(2, 3), (5, 4), (9, 1)])


@pytest.mark.parametrize("i", [-1, 5, 100])
def test_index_errors(i):
    v = SparseVector(5)
    with raises_only(IndexError):
        v[i]
    with raises_only(IndexError):
        v[i] = 1


def test_constructor_index_error():
    with raises_only(IndexError):
        SparseVector(3, {3: 1.0})


def test_add_cancels_to_zero():
    v = SparseVector(3, {0: 1.0, 1: 2.0})
    w = SparseVector(3, {0: -1.0})
    s = v + w
    assert same(s.items(), [(1, 2.0)]) and same(s.nnz, 1)


def test_subtract():
    v = SparseVector(3, {0: 5, 2: 1})
    w = SparseVector(3, {0: 5, 1: 2})
    assert same((v - w).items(), [(1, -2), (2, 1)])


def test_scalar_multiplication_both_sides():
    v = SparseVector(3, {1: 2.0})
    assert same((v * 3).items(), [(1, 6.0)]) and same((3 * v).items(), [(1, 6.0)])
    assert same((v * 0).nnz, 0)


def test_operands_not_mutated():
    v = SparseVector(3, {0: 1})
    w = SparseVector(3, {0: 2, 2: 3})
    v + w
    v - w
    v * 5
    assert same(v.items(), [(0, 1)]) and same(w.items(), [(0, 2), (2, 3)])


def test_length_mismatch():
    with raises_only(ValueError):
        SparseVector(3).dot(SparseVector(4))
    with raises_only(ValueError):
        SparseVector(3) + SparseVector(4)


def test_equality():
    assert same(SparseVector(3, {1: 2}), SparseVector(3, {1: 2, 0: 0}))
    assert SparseVector(3, {1: 2}) != SparseVector(4, {1: 2})
    assert SparseVector(3, {1: 2}) != SparseVector(3, {1: 3})


def test_dot_disjoint_and_large():
    v = SparseVector(10**9, {i * 1000: 1.0 for i in range(1000)})
    w = SparseVector(10**9, {i * 1000 + 1: 1.0 for i in range(1000)})
    assert same(v.dot(w), 0) and same(len(v), 10**9)
    assert same(v.dot(v), 1000.0)
