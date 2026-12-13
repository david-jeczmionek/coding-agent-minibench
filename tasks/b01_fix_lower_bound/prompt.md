The function below should return the index of the first element that is `>= target` in a list sorted in ascending order, or `len(values)` if there is none. It hangs on some inputs and returns wrong indices on others. Fix it.

Keep the name and the signature. It must stay a binary search: at most about `2 * log2(n) + 5` element reads for a list of `n` items (no linear scan). `values` may be any sequence that supports `len()` and indexing.

```python
{{given}}
```

Examples of the correct behaviour:
```python
>>> first_at_least([1, 3, 3, 5], 3)
1
>>> first_at_least([1, 3], 4)
2
```
