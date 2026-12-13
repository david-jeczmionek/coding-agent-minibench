Write `parse_duration(text: str) -> int` that converts a compact duration such as "2d 4h 30m 15s" into seconds.

Rules:
- A duration is one or more parts. Each part is a non-negative integer directly followed by a unit: `d` (86400 s), `h` (3600 s), `m` (60 s) or `s` (1 s). Units are case-insensitive.
- Parts may be separated by spaces and/or commas, or written without a separator ("1h30m"). Leading and trailing whitespace is ignored.
- Units must appear in the order d, h, m, s, and each unit at most once.
- Raise `ValueError` for anything else: empty text, a number without a unit, a space between number and unit, an unknown unit, decimals, negative numbers, repeated or out-of-order units.

Examples:
```python
>>> parse_duration("1h30m")
5400
>>> parse_duration("2d, 15s")
172815
```
