import random

import pytest

from solution import rle_decode, rle_encode


def test_example_encode():
    assert rle_encode([[0, 1], [1, 1]]) == {"size": [2, 2], "counts": [1, 3]}


def test_example_decode():
    assert rle_decode({"size": [2, 3], "counts": [2, 2, 2]}) == [[0, 1, 0], [0, 1, 0]]


def test_column_major_not_row_major():
    mask = [[1, 0, 0],
            [1, 0, 0]]
    assert rle_encode(mask)["counts"] == [0, 2, 4]


def test_starts_with_one():
    assert rle_encode([[1]]) == {"size": [1, 1], "counts": [0, 1]}


def test_all_zeros_and_all_ones():
    assert rle_encode([[0, 0], [0, 0]])["counts"] == [4]
    assert rle_encode([[1, 1, 1]])["counts"] == [0, 3]


def test_empty_mask():
    assert rle_encode([]) == {"size": [0, 0], "counts": []}
    assert rle_decode({"size": [0, 0], "counts": []}) == []


def test_single_column_runs():
    mask = [[0], [1], [1], [0], [1]]
    assert rle_encode(mask)["counts"] == [1, 2, 1, 1]


def test_round_trip_random():
    rng = random.Random(2)
    for _ in range(200):
        h, w = rng.randint(1, 12), rng.randint(1, 12)
        p = rng.random()
        mask = [[int(rng.random() < p) for _ in range(w)] for _ in range(h)]
        rle = rle_encode(mask)
        assert rle["size"] == [h, w] and sum(rle["counts"]) == h * w
        assert rle_decode(rle) == mask


def test_decode_zero_length_runs():
    assert rle_decode({"size": [2, 2], "counts": [0, 2, 0, 2]}) == [[1, 1], [1, 1]]


def test_encode_errors():
    with pytest.raises(ValueError):
        rle_encode([[0, 1], [1]])
    with pytest.raises(ValueError):
        rle_encode([[0, 2]])


def test_decode_errors():
    with pytest.raises(ValueError):
        rle_decode({"size": [2, 2], "counts": [1, 2]})
    with pytest.raises(ValueError):
        rle_decode({"size": [1, 2], "counts": [3, -1]})


def test_large_mask():
    mask = [[(x // 7 + y // 5) % 2 for x in range(300)] for y in range(200)]
    assert rle_decode(rle_encode(mask)) == mask
