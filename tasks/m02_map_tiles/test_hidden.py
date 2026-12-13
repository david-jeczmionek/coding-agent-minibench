import random

import pytest

from solution import lonlat_to_tile, tile_bounds, tiles_for_bbox


def test_example_point():
    assert lonlat_to_tile(8.5417, 47.3769, 10) == (536, 358)


def test_example_antimeridian():
    assert tiles_for_bbox(170, -10, -170, 10, 2) == [(0, 1), (0, 2), (3, 1), (3, 2)]


def test_zoom_zero():
    assert lonlat_to_tile(123.4, -56.7, 0) == (0, 0)
    assert tiles_for_bbox(-180, -85, 180, 85, 0) == [(0, 0)]


def test_quadrants_zoom_one():
    assert lonlat_to_tile(-90, 45, 1) == (0, 0)
    assert lonlat_to_tile(90, 45, 1) == (1, 0)
    assert lonlat_to_tile(-90, -45, 1) == (0, 1)
    assert lonlat_to_tile(90, -45, 1) == (1, 1)


def test_clamping():
    assert lonlat_to_tile(0, 89.9, 3) == (4, 0)
    assert lonlat_to_tile(0, -89.9, 3) == (4, 7)
    assert lonlat_to_tile(180, 0, 3) == (7, 4)
    assert lonlat_to_tile(-180, 0, 3) == (0, 4)


def test_returns_ints():
    x, y = lonlat_to_tile(10.0, 10.0, 5)
    assert type(x) is int and type(y) is int


def test_bounds_of_world_tile():
    w, s, e, n = tile_bounds(0, 0, 0)
    assert (w, e) == (-180.0, 180.0)
    assert n == pytest.approx(85.0511287798, abs=1e-6) and s == pytest.approx(-85.0511287798, abs=1e-6)


def test_bounds_known_tile():
    assert tile_bounds(536, 358, 10) == pytest.approx((8.4375, 47.27922900257082, 8.7890625, 47.51720069783939), abs=1e-9)


def test_bounds_and_point_agree():
    rng = random.Random(8)
    for _ in range(300):
        z = rng.randint(0, 18)
        x, y = rng.randrange(2 ** z), rng.randrange(2 ** z)
        w, s, e, n = tile_bounds(x, y, z)
        assert w < e and s < n
        assert lonlat_to_tile((w + e) / 2, (s + n) / 2, z) == (x, y)


def test_bbox_plain():
    assert tiles_for_bbox(-10, -10, 10, 10, 2) == [(1, 1), (1, 2), (2, 1), (2, 2)]


def test_bbox_single_point():
    assert tiles_for_bbox(8.5417, 47.3769, 8.5417, 47.3769, 10) == [(536, 358)]


def test_bbox_sorted_and_count():
    tiles = tiles_for_bbox(5.9, 45.8, 10.5, 47.8, 8)
    assert tiles == sorted(tiles) and len(tiles) == len(set(tiles))
    xs = {x for x, _ in tiles}
    ys = {y for _, y in tiles}
    assert len(tiles) == len(xs) * len(ys)
    assert (min(xs), min(ys)) == lonlat_to_tile(5.9, 47.8, 8) and (max(xs), max(ys)) == lonlat_to_tile(10.5, 45.8, 8)


def test_bbox_antimeridian_high_zoom():
    tiles = tiles_for_bbox(179.9, 0, -179.9, 0.1, 10)
    assert {x for x, _ in tiles} == {0, 1023}


@pytest.mark.parametrize("zoom", [-1, 25, 1.5])
def test_bad_zoom(zoom):
    with pytest.raises(ValueError):
        lonlat_to_tile(0, 0, zoom)
    with pytest.raises(ValueError):
        tile_bounds(0, 0, zoom)
    with pytest.raises(ValueError):
        tiles_for_bbox(0, 0, 1, 1, zoom)


def test_south_above_north():
    with pytest.raises(ValueError):
        tiles_for_bbox(0, 10, 1, 5, 3)
