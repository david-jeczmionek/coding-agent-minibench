import pytest

from solution import SparseVector


def test_example():
    v = SparseVector(5, {0: 2.0, 3: 1.5})
    w = SparseVector(5, {3: 2.0, 4: 1.0})
    assert (v.dot(w), (v + w).items(), v.nnz) == (3.0, [(0, 2.0), (3, 3.5), (4, 1.0)], 2)


def test_get_set_and_zero_removes():
    v = SparseVector(4)
    assert v[2] == 0 and v.nnz == 0 and len(v) == 4
    v[2] = 7
    assert v[2] == 7 and v.nnz == 1
    v[2] = 0
    assert v.nnz == 0 and v.items() == []


def test_zeros_in_constructor_not_stored():
    v = SparseVector(3, {0: 0, 1: 0.0, 2: 5})
    assert v.nnz == 1 and v.items() == [(2, 5)]


def test_items_sorted():
    assert SparseVector(10, {9: 1, 2: 3, 5: 4}).items() == [(2, 3), (5, 4), (9, 1)]


@pytest.mark.parametrize("i", [-1, 5, 100])
def test_index_errors(i):
    v = SparseVector(5)
    with pytest.raises(IndexError):
        v[i]
    with pytest.raises(IndexError):
        v[i] = 1


def test_constructor_index_error():
    with pytest.raises(IndexError):
        SparseVector(3, {3: 1.0})


def test_add_cancels_to_zero():
    v = SparseVector(3, {0: 1.0, 1: 2.0})
    w = SparseVector(3, {0: -1.0})
    s = v + w
    assert s.items() == [(1, 2.0)] and s.nnz == 1


def test_subtract():
    v = SparseVector(3, {0: 5, 2: 1})
    w = SparseVector(3, {0: 5, 1: 2})
    assert (v - w).items() == [(1, -2), (2, 1)]


def test_scalar_multiplication_both_sides():
    v = SparseVector(3, {1: 2.0})
    assert (v * 3).items() == [(1, 6.0)] and (3 * v).items() == [(1, 6.0)]
    assert (v * 0).nnz == 0


def test_operands_not_mutated():
    v = SparseVector(3, {0: 1})
    w = SparseVector(3, {0: 2, 2: 3})
    v + w
    v - w
    v * 5
    assert v.items() == [(0, 1)] and w.items() == [(0, 2), (2, 3)]


def test_length_mismatch():
    with pytest.raises(ValueError):
        SparseVector(3).dot(SparseVector(4))
    with pytest.raises(ValueError):
        SparseVector(3) + SparseVector(4)


def test_equality():
    assert SparseVector(3, {1: 2}) == SparseVector(3, {1: 2, 0: 0})
    assert SparseVector(3, {1: 2}) != SparseVector(4, {1: 2})
    assert SparseVector(3, {1: 2}) != SparseVector(3, {1: 3})


def test_dot_disjoint_and_large():
    v = SparseVector(10**9, {i * 1000: 1.0 for i in range(1000)})
    w = SparseVector(10**9, {i * 1000 + 1: 1.0 for i in range(1000)})
    assert v.dot(w) == 0 and len(v) == 10**9
    assert v.dot(v) == 1000.0
