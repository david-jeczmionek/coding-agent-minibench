import bisect
import math
import random

import pytest

from solution import first_at_least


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
    assert first_at_least([1, 3, 3, 5], 3) == 1


def test_example_past_the_end():
    assert first_at_least([1, 3], 4) == 2


@pytest.mark.parametrize("values, target, expected", [
    ([], 5, 0), ([7], 7, 0), ([7], 8, 1), ([7], 6, 0), ([1, 2, 3], 0, 0), ([1, 2, 3], 3, 2),
    ([1, 2, 3], 4, 3), ([2, 2, 2, 2], 2, 0), ([-5, -3, 0, 4], -4, 1), ([1.5, 2.5], 2.0, 1),
])
def test_cases(values, target, expected):
    assert first_at_least(values, target) == expected


def test_matches_bisect_on_random_lists():
    rng = random.Random(5)
    for _ in range(400):
        values = sorted(rng.randint(-20, 20) for _ in range(rng.randint(0, 30)))
        target = rng.randint(-25, 25)
        assert first_at_least(values, target) == bisect.bisect_left(values, target)


def test_logarithmic_reads():
    n = 1_000_000
    for target in (-1, 0, 777_777, 1_999_998, 2_000_001):
        seq = CountingSeq(n)
        assert first_at_least(seq, target) == bisect.bisect_left(range(0, 2 * n, 2), target)
        assert seq.reads <= 2 * math.log2(n) + 5
