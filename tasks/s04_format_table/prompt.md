Write `format_table(headers: list[str], rows: list[list], max_width: int = 20) -> str` that renders rows as a plain-text table.

- Every cell is converted to text: `None` becomes an empty cell, floats are written with exactly 2 decimals (`f"{x:.2f}"`), everything else with `str()`.
- A cell (header cells included) longer than `max_width` characters is cut to its first `max_width - 1` characters followed by `"…"` (one character, U+2026).
- The width of a column is the length of its longest cell after cutting, header included.
- Numbers (`int` and `float`, but not `bool`) are right-aligned; everything else, headers included, is left-aligned.
- Columns are joined with `" | "`. The header line is followed by a rule made of `-` characters as wide as each column, joined with `"-+-"`.
- Trailing spaces are removed from every line. Lines are joined with `"\n"`, with no newline at the end.
- Raise `ValueError` if a row does not have exactly as many cells as there are headers, or if `max_width < 2`.

Example:
```python
>>> print(format_table(["name", "km2"], [["Lake Zurich", 88.66], ["Greifensee", 8.45]]))
name        | km2
------------+------
Lake Zurich | 88.66
Greifensee  |  8.45
```
