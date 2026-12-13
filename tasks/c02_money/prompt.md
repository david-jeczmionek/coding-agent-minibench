Write an immutable value class `Money` for amounts in a currency with 2 decimal places (cents).

- `Money(amount, currency)`: `amount` is an `int`, a decimal string or a `decimal.Decimal`; a `float` raises `TypeError`. The amount is rounded to cents with round-half-even. `currency` must be a 3-letter uppercase code such as `"CHF"`, otherwise `ValueError`.
- Attributes `amount` (a `Decimal` with exactly 2 decimal places) and `currency`. Instances are immutable: assigning any attribute raises `AttributeError`. They are hashable, and equal when amount and currency are equal.
- `a + b` and `a - b` for two `Money` values of the same currency (`ValueError` for different currencies, `TypeError` if `b` is not `Money`); `-a`.
- `a * n` for an `int` or `Decimal` `n`, rounded half-even to cents. Multiplying by a `float` or by `Money` raises `TypeError`.
- `allocate(ratios: list[int]) -> list[Money]` splits the amount in proportion to non-negative integer ratios so that the parts add up exactly to the original amount. Each part first gets its exact share rounded down to whole cents; the cents that are left over go one each to the parts with the largest remainders, ties to the earlier part. For a negative amount, allocate the absolute value and negate every part. Raise `ValueError` if `ratios` is empty, contains a negative number, or sums to zero.
- `str(m)` gives `"CHF 1234.50"`; negative amounts `"CHF -0.05"`; a zero amount never shows a minus sign.

Example:
```python
>>> [str(p) for p in Money("100.00", "CHF").allocate([1, 1, 1])]
['CHF 33.34', 'CHF 33.33', 'CHF 33.33']
>>> str(Money("0.125", "EUR") + Money(2, "EUR"))
'EUR 2.12'
```
