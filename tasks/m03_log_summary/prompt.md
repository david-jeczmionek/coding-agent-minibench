Log lines have the form `"2026-03-14T09:26:53Z LEVEL component: message"`: a UTC timestamp, one space, a level that is exactly one of `DEBUG`, `INFO`, `WARNING`, `ERROR`, one space, a component made of `[a-z0-9_.-]` characters (at least one), a colon, one space, and a non-empty message (which may contain spaces and colons).

Write two functions:

1. `parse_line(line: str) -> dict | None` returns `{"time": datetime, "level": str, "component": str, "message": str}` with a timezone-aware `datetime` in UTC, or `None` if the line does not match the format, including impossible dates or times such as `2026-02-30` or `25:00:00`. Trailing whitespace (such as `"\n"`) is ignored.
2. `summarize(lines: Iterable[str]) -> dict` returns
   - `"total"`: number of valid lines,
   - `"malformed"`: number of invalid lines; blank lines (empty or only whitespace) are skipped and not counted at all,
   - `"by_level"`: `{level: count}` for the levels that occur,
   - `"errors_by_component"`: `{component: count}` of `ERROR` lines,
   - `"first"` and `"last"`: the earliest and latest timestamps as `"YYYY-MM-DDTHH:MM:SSZ"` strings (lines may be out of order), or `None` if there is no valid line.
   `lines` may be a generator.

Example:
```python
>>> summarize(["2026-03-14T09:26:53Z ERROR ingest: tile 7 failed", "garbage", "2026-03-14T09:27:00Z INFO ingest: done"])
{'total': 2, 'malformed': 1, 'by_level': {'ERROR': 1, 'INFO': 1}, 'errors_by_component': {'ingest': 1}, 'first': '2026-03-14T09:26:53Z', 'last': '2026-03-14T09:27:00Z'}
```
