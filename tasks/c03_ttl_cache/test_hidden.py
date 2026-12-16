import contextlib
import pytest

from solution import TTLCache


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


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


def test_example():
    now = [0.0]
    c = TTLCache(max_size=2, ttl=10, clock=lambda: now[0])
    c.set("a", 1)
    c.set("b", 2, ttl=5)
    c.set("c", 3)
    assert same((c.get("a"), c.get("b"), c.get("c")), (1, None, 3))


def test_expires_exactly_at_ttl():
    c, clock = None, Clock()
    c = TTLCache(5, 10, clock=clock)
    c.set("k", "v")
    clock.t = 9.999
    assert same(c.get("k"), "v") and "k" in c
    clock.t = 10.0
    assert c.get("k") is None and "k" not in c and same(len(c), 0)


def test_per_entry_ttl_and_default():
    clock = Clock()
    c = TTLCache(5, 100, clock=clock)
    c.set("short", 1, ttl=1)
    clock.t = 2
    assert same(c.get("short", "gone"), "gone")


def test_replace_existing_updates_expiry_without_eviction():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("a", 1)
    c.set("b", 2)
    clock.t = 5
    c.set("a", 11)
    assert same(len(c), 2) and same(c.get("b"), 2)
    clock.t = 12
    assert same(c.get("a"), 11) and c.get("b") is None


def test_expired_entries_free_space_before_eviction():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("old", 1, ttl=1)
    c.set("keep", 2)
    clock.t = 3
    c.set("new", 3)
    assert same(c.get("keep"), 2) and same(c.get("new"), 3) and same(len(c), 2)


def test_eviction_tie_goes_to_earliest_set():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("first", 1)
    c.set("second", 2)
    c.set("third", 3)
    assert c.get("first") is None and same(c.get("second"), 2) and same(c.get("third"), 3)


def test_get_does_not_refresh():
    clock = Clock()
    c = TTLCache(3, 10, clock=clock)
    c.set("a", 1)
    clock.t = 9
    assert same(c.get("a"), 1)
    clock.t = 10
    assert c.get("a") is None


def test_len_and_contains_ignore_expired():
    clock = Clock()
    c = TTLCache(10, 5, clock=clock)
    for i in range(4):
        c.set(i, i, ttl=i + 1)
    clock.t = 2.5
    assert same(len(c), 2) and 0 not in c and 1 not in c and 2 in c and 3 in c


def test_delete():
    c = TTLCache(2, 10, clock=Clock())
    c.set("a", 1)
    c.delete("a")
    c.delete("missing")
    assert c.get("a") is None and same(len(c), 0)


def test_stores_none_and_falsy_values():
    c = TTLCache(3, 10, clock=Clock())
    c.set("z", 0)
    c.set("n", None)
    assert same(c.get("z", "default"), 0) and "n" in c


@pytest.mark.parametrize("max_size, ttl", [(0, 1), (-1, 1), (1, 0), (1, -5)])
def test_invalid(max_size, ttl):
    with raises_only(ValueError):
        TTLCache(max_size, ttl, clock=Clock())
