from solution import SparseVector


def test_example():
    v = SparseVector(5, {0: 2.0, 3: 1.5})
    w = SparseVector(5, {3: 2.0, 4: 1.0})
    assert (v.dot(w), (v + w).items(), v.nnz) == (3.0, [(0, 2.0), (3, 3.5), (4, 1.0)], 2)
