Write a class `SparseVector`: a vector of fixed length that stores only its non-zero entries.

- `SparseVector(length, entries=None)`: `entries` is an optional dict `{index: value}`. Zero values are not stored. Every index must satisfy `0 <= index < length`, otherwise raise `IndexError`.
- `v[i]` returns the value at `i` (`0` if nothing is stored); `v[i] = x` sets it (setting `0` removes the entry). Indices outside `0 <= i < length` raise `IndexError` (no negative indexing).
- `len(v)` is the length of the vector; `v.nnz` (a property) is the number of stored non-zero entries.
- `v.items()` returns the stored entries as a list of `(index, value)` pairs sorted by index.
- `v.dot(w)`, `v + w` and `v - w` (new vectors), `v * k` and `k * v` for a number `k` (new vector). Raise `ValueError` if the lengths of two vectors differ. Operations never modify their operands, and results never store zeros.
- The cost of every operation depends on the number of stored entries, not on `length`: a vector can be 10^9 long.
- `v == w` is `True` when both have the same length and the same values at every index.

Example:
```python
>>> v = SparseVector(5, {0: 2.0, 3: 1.5})
>>> w = SparseVector(5, {3: 2.0, 4: 1.0})
>>> v.dot(w), (v + w).items(), v.nnz
(3.0, [(0, 2.0), (3, 3.5), (4, 1.0)], 2)
```
