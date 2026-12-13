from solution import rle_decode, rle_encode


def test_example_encode():
    assert rle_encode([[0, 1], [1, 1]]) == {"size": [2, 2], "counts": [1, 3]}


def test_example_decode():
    assert rle_decode({"size": [2, 3], "counts": [2, 2, 2]}) == [[0, 1, 0], [0, 1, 0]]
