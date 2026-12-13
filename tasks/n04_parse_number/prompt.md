Write `parse_number(text: str, locale: str) -> float` for numbers written with locale-specific separators.

| locale | thousands separator | decimal point | example |
|---|---|---|---|
| `"en"` | `,` | `.` | `1,234.5` |
| `"de"` | `.` | `,` | `1.234,5` |
| `"ch"` | `'` | `.` | `1'234.5` |
| `"fr"` | a space, U+00A0 or U+202F | `,` | `1 234,5` |

- Thousands separators are optional. If they are used, the first group has 1 to 3 digits and every later group exactly 3 digits (`"1,23,456"` is invalid in `"en"`).
- At least one digit must come before the decimal point; the decimal part is optional but, if the decimal point is present, it must be followed by at least one digit.
- An optional leading `+` or `-`, or parentheses around the whole number for a negative amount (`"(1,234.50)"` is -1234.5).
- A `%` directly after the digits (inside the parentheses, if any) divides the value by 100.
- Whitespace around the whole text is ignored. Raise `ValueError` for an unknown locale and for anything else that does not follow these rules.

Examples:
```python
>>> parse_number("1.234,5", "de")
1234.5
>>> parse_number("-12.5%", "en")
-0.125
```
