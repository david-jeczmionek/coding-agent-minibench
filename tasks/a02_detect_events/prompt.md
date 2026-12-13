Write `detect_events(values: list[float | None], threshold: float, min_length: int = 1, max_gap: int = 0) -> list[tuple[int, int]]`.

An exceedance is a sample whose value is strictly greater than `threshold`. `None` marks a missing sample.

1. Find runs of consecutive exceedances.
2. Merge two neighbouring runs when the samples between them number at most `max_gap` and none of them is missing (`None`). Merging repeats, so several runs can become one event.
3. Keep only events whose length `end - start + 1` (merged gap samples included) is at least `min_length`.

Return the events as `(start, end)` index pairs, both inclusive, in order.

Examples:
```python
>>> detect_events([0, 5, 6, 0, 7, 0, 0, 8], threshold=4)
[(1, 2), (4, 4), (7, 7)]
>>> detect_events([0, 5, 6, 0, 7, 0, 0, 8], threshold=4, max_gap=1, min_length=3)
[(1, 4)]
```
