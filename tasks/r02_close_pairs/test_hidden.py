import contextlib
import random
import time

import pytest

from solution import count_close_pairs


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


def original(values, max_diff):
    count = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if abs(values[i] - values[j]) <= max_diff:
                count += 1
    return count


def test_example_ints():
    assert same(count_close_pairs([1, 5, 3, 3], 2), 5)


def test_example_float_rounding():
    assert same(count_close_pairs([0.1, 0.4], 0.3), 0)


@pytest.mark.parametrize("values, max_diff", [
    ([], 1), ([5], 0), ([2, 2, 2], 0), ([1, 2, 3], -1), ([-5, 5], 10), ([-5, 5], 9.999),
    ([0.1, 0.2, 0.3], 0.1), ([0.3, 0.1, 0.4, 0.7], 0.3), ([1e16, 1e16 + 2, 1e16 + 4], 2),
])
def test_same_as_original(values, max_diff):
    assert same(count_close_pairs(values, max_diff), original(values, max_diff))


def test_random_ints_and_floats():
    rng = random.Random(4)
    for _ in range(200):
        values = [rng.randint(-30, 30) for _ in range(rng.randint(0, 40))]
        d = rng.randint(-2, 15)
        assert same(count_close_pairs(values, d), original(values, d))
        fvalues = [round(rng.uniform(-3, 3), 1) for _ in range(rng.randint(0, 40))]
        fd = round(rng.uniform(0, 1.5), 1)
        assert same(count_close_pairs(fvalues, fd), original(fvalues, fd))


def test_input_not_modified():
    values = [3, 1, 2]
    count_close_pairs(values, 1)
    assert same(values, [3, 1, 2])


def test_fast_on_200k_values():
    rng = random.Random(1)
    values = [rng.randint(0, 10**7) for _ in range(200_000)]
    start = time.perf_counter()
    result = count_close_pairs(values, 50)
    elapsed = time.perf_counter() - start
    xs = sorted(values)
    expected, left = 0, 0
    for right, b in enumerate(xs):
        while b - xs[left] > 50:
            left += 1
        expected += right - left
    assert same(result, expected)
    assert elapsed < 10
