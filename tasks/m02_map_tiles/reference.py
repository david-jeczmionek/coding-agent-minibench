import math

MAX_LAT = 85.0511287798


def _check_zoom(zoom) -> int:
    if not isinstance(zoom, int) or isinstance(zoom, bool) or not 0 <= zoom <= 24:
        raise ValueError("zoom must be an integer from 0 to 24")
    return 2 ** zoom


def lonlat_to_tile(lon: float, lat: float, zoom: int) -> tuple[int, int]:
    n = _check_zoom(zoom)
    lat = max(-MAX_LAT, min(MAX_LAT, lat))
    x = math.floor((lon + 180.0) / 360.0 * n)
    y = math.floor((1.0 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2.0 * n)
    return min(max(x, 0), n - 1), min(max(y, 0), n - 1)


def tile_bounds(x: int, y: int, zoom: int) -> tuple[float, float, float, float]:
    n = _check_zoom(zoom)

    def lat(row: int) -> float:
        return math.degrees(math.atan(math.sinh(math.pi * (1 - 2 * row / n))))

    return x / n * 360.0 - 180.0, lat(y + 1), (x + 1) / n * 360.0 - 180.0, lat(y)


def tiles_for_bbox(west, south, east, north, zoom) -> list[tuple[int, int]]:
    n = _check_zoom(zoom)
    if south > north:
        raise ValueError("south must not be greater than north")
    x0, y0 = lonlat_to_tile(west, north, zoom)
    x1, y1 = lonlat_to_tile(east, south, zoom)
    columns = range(x0, x1 + 1) if west <= east else list(range(0, x1 + 1)) + list(range(x0, n))
    return sorted((x, y) for x in set(columns) for y in range(y0, y1 + 1))
