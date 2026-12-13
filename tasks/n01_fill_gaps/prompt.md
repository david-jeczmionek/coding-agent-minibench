Write `fill_gaps(values: list[float | None], max_gap: int) -> list[float | None]` that fills missing samples by linear interpolation between the nearest present neighbours.

- A sample is missing if it is `None` or a float NaN.
- A gap (a run of consecutive missing samples) is filled only if it has at most `max_gap` samples and has a present sample on both sides. Gaps at the start or the end are never filled.
- Filled values are floats: for a gap between `values[i] = a` and `values[j] = b`, position `k` gets `a + (b - a) * (k - i) / (j - i)`.
- Missing samples that are not filled are `None` in the output (NaN becomes `None`). Present values are returned unchanged.
- The input list is not modified. Raise `ValueError` if `max_gap < 0`.

Examples:
```python
>>> fill_gaps([1.0, None, 3.0, None, None, None, 7.0], max_gap=2)
[1.0, 2.0, 3.0, None, None, None, 7.0]
>>> fill_gaps([None, 2.0, None, 4.0], max_gap=1)
[None, 2.0, 3.0, 4.0]
```
