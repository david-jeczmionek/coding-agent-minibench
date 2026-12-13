Write `variance(values, ddof: int = 1) -> float | None` that computes the variance of an iterable of numbers.

- It must be accurate when the values are large and close together (for example 1e9 plus small offsets), where the textbook formula `sum(x*x)/n - mean*mean` loses all precision.
- `values` may be any iterable, including a generator that can only be read once.
- `ddof` is the delta degrees of freedom: the sum of squared deviations is divided by `n - ddof`. Return `None` if `n - ddof <= 0`.
- Raise `ValueError` if any value is NaN or infinite.

Examples:
```python
>>> variance([2, 4, 4, 4, 5, 5, 7, 9], ddof=0)
4.0
>>> variance([1e9 + 4, 1e9 + 7, 1e9 + 13, 1e9 + 16])
30.0
```
