Write three functions for Web-Mercator XYZ map tiles (the scheme used by OpenStreetMap), where `n = 2 ** zoom` tiles cover the world in each direction, x grows eastwards from longitude -180 and y grows southwards from the northern edge.

1. `lonlat_to_tile(lon: float, lat: float, zoom: int) -> tuple[int, int]`: the tile containing the point, with `x = floor((lon + 180) / 360 * n)` and `y = floor((1 - asinh(tan(lat_rad)) / pi) / 2 * n)`. First clamp the latitude to ±85.0511287798 (the limit of the projection); afterwards clamp x and y to `[0, n - 1]` (so longitude 180 falls in the last column).
2. `tile_bounds(x: int, y: int, zoom: int) -> tuple[float, float, float, float]`: `(west, south, east, north)` of the tile in degrees.
3. `tiles_for_bbox(west, south, east, north, zoom) -> list[tuple[int, int]]`: every tile from the one containing `(west, north)` to the one containing `(east, south)`, inclusive in both directions, sorted by `(x, y)`. If `west > east` the box crosses the antimeridian: it covers the columns from `west` up to the last column and from the first column up to `east`.

All three raise `ValueError` if `zoom` is not an integer from 0 to 24; `tiles_for_bbox` also raises it if `south > north`.

Examples:
```python
>>> lonlat_to_tile(8.5417, 47.3769, 10)
(536, 358)
>>> tiles_for_bbox(170, -10, -170, 10, 2)
[(0, 1), (0, 2), (3, 1), (3, 2)]
```
