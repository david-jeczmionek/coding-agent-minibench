from solution import lonlat_to_tile, tiles_for_bbox


def test_example_point():
    assert lonlat_to_tile(8.5417, 47.3769, 10) == (536, 358)


def test_example_antimeridian():
    assert tiles_for_bbox(170, -10, -170, 10, 2) == [(0, 1), (0, 2), (3, 1), (3, 2)]
