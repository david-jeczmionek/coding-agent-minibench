Write `parse_coordinate(text: str) -> tuple[float, float]` that reads a latitude/longitude pair written in one of three notations and returns `(lat, lon)` in decimal degrees, each rounded to 6 decimals.

Notations (whitespace around tokens is flexible, letters are case-insensitive):
1. Decimal: `"47.3769, 8.5417"`: latitude first, then a comma, then longitude; values may carry a `+` or `-` sign.
2. Hemisphere letters: `"N47.3769 E8.5417"` or `"47.3769N 8.5417E"`: the letter comes directly before or after an unsigned number. `S` and `W` make the value negative. The two parts are separated by whitespace and/or a comma. The first part must use N or S, the second E or W.
3. Degrees, minutes, seconds: `47°22'36.8"N 8°32'30.1"E`: degrees followed by `°`, then optional minutes followed by `'`, then optional seconds followed by `"`, then the hemisphere letter. Minutes and seconds must be below 60. The two parts are separated by whitespace and/or a comma; the first must use N or S, the second E or W.

Latitude must be within [-90, 90] and longitude within [-180, 180]. Raise `ValueError` for out-of-range values and for text that matches none of the notations.

Examples:
```python
>>> parse_coordinate("47.3769, 8.5417")
(47.3769, 8.5417)
>>> parse_coordinate("33°51'35.9\"S 151°12'40.0\"E")
(-33.859972, 151.211111)
```
