import bisect
import contextlib
import math
import random

import pytest

from solution import first_at_least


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


class CountingSeq:
    """A read-only sequence that counts element reads (iteration also goes through __getitem__)."""

    def __init__(self, n):
        self.n, self.reads = n, 0

    def __len__(self):
        return self.n

    def __getitem__(self, i):
        if not 0 <= i < self.n:
            raise IndexError(i)
        self.reads += 1
        return 2 * i


def test_example_duplicates():
    assert same(first_at_least([1, 3, 3, 5], 3), 1)


def test_example_past_the_end():
    assert same(first_at_least([1, 3], 4), 2)


@pytest.mark.parametrize("values, target, expected", [
    ([], 5, 0), ([7], 7, 0), ([7], 8, 1), ([7], 6, 0), ([1, 2, 3], 0, 0), ([1, 2, 3], 3, 2),
    ([1, 2, 3], 4, 3), ([2, 2, 2, 2], 2, 0), ([-5, -3, 0, 4], -4, 1), ([1.5, 2.5], 2.0, 1),
])
def test_cases(values, target, expected):
    assert same(first_at_least(values, target), expected)


def test_matches_bisect_on_random_lists():
    rng = random.Random(5)
    for _ in range(400):
        values = sorted(rng.randint(-20, 20) for _ in range(rng.randint(0, 30)))
        target = rng.randint(-25, 25)
        assert same(first_at_least(values, target), bisect.bisect_left(values, target))


def test_logarithmic_reads():
    n = 1_000_000
    for target in (-1, 0, 777_777, 1_999_998, 2_000_001):
        seq = CountingSeq(n)
        assert same(first_at_least(seq, target), bisect.bisect_left(range(0, 2 * n, 2), target))
        assert seq.reads <= 2 * math.log2(n) + 5
