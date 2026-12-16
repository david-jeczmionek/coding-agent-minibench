import contextlib
import random

import pytest

from solution import rle_decode, rle_encode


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


def test_example_encode():
    assert same(rle_encode([[0, 1], [1, 1]]), {"size": [2, 2], "counts": [1, 3]})


def test_example_decode():
    assert same(rle_decode({"size": [2, 3], "counts": [2, 2, 2]}), [[0, 1, 0], [0, 1, 0]])


def test_column_major_not_row_major():
    mask = [[1, 0, 0],
            [1, 0, 0]]
    assert same(rle_encode(mask)["counts"], [0, 2, 4])


def test_starts_with_one():
    assert same(rle_encode([[1]]), {"size": [1, 1], "counts": [0, 1]})


def test_all_zeros_and_all_ones():
    assert same(rle_encode([[0, 0], [0, 0]])["counts"], [4])
    assert same(rle_encode([[1, 1, 1]])["counts"], [0, 3])


def test_empty_mask():
    assert same(rle_encode([]), {"size": [0, 0], "counts": []})
    assert same(rle_decode({"size": [0, 0], "counts": []}), [])


def test_single_column_runs():
    mask = [[0], [1], [1], [0], [1]]
    assert same(rle_encode(mask)["counts"], [1, 2, 1, 1])


def test_round_trip_random():
    rng = random.Random(2)
    for _ in range(200):
        h, w = rng.randint(1, 12), rng.randint(1, 12)
        p = rng.random()
        mask = [[int(rng.random() < p) for _ in range(w)] for _ in range(h)]
        rle = rle_encode(mask)
        assert same(rle["size"], [h, w]) and same(sum(rle["counts"]), h * w)
        assert same(rle_decode(rle), mask)


def test_decode_zero_length_runs():
    assert same(rle_decode({"size": [2, 2], "counts": [0, 2, 0, 2]}), [[1, 1], [1, 1]])


def test_encode_errors():
    with raises_only(ValueError):
        rle_encode([[0, 1], [1]])
    with raises_only(ValueError):
        rle_encode([[0, 2]])


def test_decode_errors():
    with raises_only(ValueError):
        rle_decode({"size": [2, 2], "counts": [1, 2]})
    with raises_only(ValueError):
        rle_decode({"size": [1, 2], "counts": [3, -1]})


def test_large_mask():
    mask = [[(x // 7 + y // 5) % 2 for x in range(300)] for y in range(200)]
    assert same(rle_decode(rle_encode(mask)), mask)
