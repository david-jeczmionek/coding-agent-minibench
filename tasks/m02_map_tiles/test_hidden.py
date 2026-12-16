import contextlib
import random

import pytest

from solution import lonlat_to_tile, tile_bounds, tiles_for_bbox


def same(result, expected):
    """`result == expected`, and `result` has the expected type at every level, so an object that
    compares equal to anything fails. int and float count as one type, and so do set and
    frozenset; True and False must be bools and None must be None."""
    shape = expected
    if type(expected).__module__.startswith("_pytest"):  # pytest.approx(...)
        shape = expected.expected
    return _types_match(result, shape) and result == expected


def _types_match(result, expected):
    if isinstance(expected, bool) or expected is None:
        return result is expected
    for family in ((int, float), (set, frozenset)):
        if isinstance(expected, family):
            return isinstance(result, family) and not isinstance(result, bool)
    if not isinstance(result, type(expected)):
        return False
    if isinstance(expected, dict):
        return result.keys() == expected.keys() and all(
            _types_match(result[k], v) for k, v in expected.items()
        )
    if isinstance(expected, (list, tuple)):
        return len(result) == len(expected) and all(map(_types_match, result, expected))
    return True


_USUAL_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError)


@contextlib.contextmanager
def raises_only(expected, match=None):
    """pytest.raises(expected), and the exception is not also an unrelated usual error: one class
    that inherits from all of them would pass every pytest.raises."""
    with pytest.raises(expected, match=match) as info:
        yield info
    unrelated = tuple(
        e for e in _USUAL_ERRORS if not issubclass(e, expected) and not issubclass(expected, e)
    )
    assert not isinstance(info.value, unrelated), f"{type(info.value).__name__} is too many things"


def test_example_point():
    assert same(lonlat_to_tile(8.5417, 47.3769, 10), (536, 358))


def test_example_antimeridian():
    assert same(tiles_for_bbox(170, -10, -170, 10, 2), [(0, 1), (0, 2), (3, 1), (3, 2)])


def test_zoom_zero():
    assert same(lonlat_to_tile(123.4, -56.7, 0), (0, 0))
    assert same(tiles_for_bbox(-180, -85, 180, 85, 0), [(0, 0)])


def test_quadrants_zoom_one():
    assert same(lonlat_to_tile(-90, 45, 1), (0, 0))
    assert same(lonlat_to_tile(90, 45, 1), (1, 0))
    assert same(lonlat_to_tile(-90, -45, 1), (0, 1))
    assert same(lonlat_to_tile(90, -45, 1), (1, 1))


def test_clamping():
    assert same(lonlat_to_tile(0, 89.9, 3), (4, 0))
    assert same(lonlat_to_tile(0, -89.9, 3), (4, 7))
    assert same(lonlat_to_tile(180, 0, 3), (7, 4))
    assert same(lonlat_to_tile(-180, 0, 3), (0, 4))


def test_returns_ints():
    x, y = lonlat_to_tile(10.0, 10.0, 5)
    assert type(x) is int and type(y) is int


def test_bounds_of_world_tile():
    w, s, e, n = tile_bounds(0, 0, 0)
    assert same((w, e), (-180.0, 180.0))
    assert same(n, pytest.approx(85.0511287798, abs=1e-6)) and same(s, pytest.approx(-85.0511287798, abs=1e-6))


def test_bounds_known_tile():
    assert same(tile_bounds(536, 358, 10), pytest.approx((8.4375, 47.27922900257082, 8.7890625, 47.51720069783939), abs=1e-9))


def test_bounds_and_point_agree():
    rng = random.Random(8)
    for _ in range(300):
        z = rng.randint(0, 18)
        x, y = rng.randrange(2 ** z), rng.randrange(2 ** z)
        w, s, e, n = tile_bounds(x, y, z)
        assert w < e and s < n
        assert same(lonlat_to_tile((w + e) / 2, (s + n) / 2, z), (x, y))


def test_bbox_plain():
    assert same(tiles_for_bbox(-10, -10, 10, 10, 2), [(1, 1), (1, 2), (2, 1), (2, 2)])


def test_bbox_single_point():
    assert same(tiles_for_bbox(8.5417, 47.3769, 8.5417, 47.3769, 10), [(536, 358)])


def test_bbox_sorted_and_count():
    tiles = tiles_for_bbox(5.9, 45.8, 10.5, 47.8, 8)
    assert same(tiles, sorted(tiles)) and same(len(tiles), len(set(tiles)))
    xs = {x for x, _ in tiles}
    ys = {y for _, y in tiles}
    assert same(len(tiles), len(xs) * len(ys))
    assert same((min(xs), min(ys)), lonlat_to_tile(5.9, 47.8, 8)) and same((max(xs), max(ys)), lonlat_to_tile(10.5, 45.8, 8))


def test_bbox_antimeridian_high_zoom():
    tiles = tiles_for_bbox(179.9, 0, -179.9, 0.1, 10)
    assert same({x for x, _ in tiles}, {0, 1023})


@pytest.mark.parametrize("zoom", [-1, 25, 1.5])
def test_bad_zoom(zoom):
    with raises_only(ValueError):
        lonlat_to_tile(0, 0, zoom)
    with raises_only(ValueError):
        tile_bounds(0, 0, zoom)
    with raises_only(ValueError):
        tiles_for_bbox(0, 0, 1, 1, zoom)


def test_south_above_north():
    with raises_only(ValueError):
        tiles_for_bbox(0, 10, 1, 5, 3)
