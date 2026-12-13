Write `round_to_step(value: float | int | str, step: str) -> str` that rounds a number to the nearest multiple of `step` in exact decimal arithmetic and returns it as a string.

- `value` may be an int, a float or a decimal string. Whitespace around a string `value` or `step` is ignored. A float is first converted with `str(value)`, so `0.1` means exactly 0.1 and not its binary approximation.
- `step` is a positive decimal string such as `"0.05"`, `"0.25"` or `"10"`.
- The result is the multiple `k * step` (k an integer) nearest to `value`. When `value` is exactly halfway between two multiples, choose the one whose `k` is even.
- The returned string has exactly as many decimal places as `step` is written with (`"0.05"` gives 2 places, `"10"` gives none) and never has a minus sign on zero.
- Raise `ValueError` if `step` is not positive, or if `value` or `step` cannot be parsed or is not finite.

Examples:
```python
>>> round_to_step(1.125, "0.05")
'1.10'
>>> round_to_step(2.675, "0.01")
'2.68'
```
