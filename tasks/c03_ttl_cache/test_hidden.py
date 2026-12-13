import pytest

from solution import TTLCache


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
    assert (c.get("a"), c.get("b"), c.get("c")) == (1, None, 3)


def test_expires_exactly_at_ttl():
    c, clock = None, Clock()
    c = TTLCache(5, 10, clock=clock)
    c.set("k", "v")
    clock.t = 9.999
    assert c.get("k") == "v" and "k" in c
    clock.t = 10.0
    assert c.get("k") is None and "k" not in c and len(c) == 0


def test_per_entry_ttl_and_default():
    clock = Clock()
    c = TTLCache(5, 100, clock=clock)
    c.set("short", 1, ttl=1)
    clock.t = 2
    assert c.get("short", "gone") == "gone"


def test_replace_existing_updates_expiry_without_eviction():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("a", 1)
    c.set("b", 2)
    clock.t = 5
    c.set("a", 11)
    assert len(c) == 2 and c.get("b") == 2
    clock.t = 12
    assert c.get("a") == 11 and c.get("b") is None


def test_expired_entries_free_space_before_eviction():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("old", 1, ttl=1)
    c.set("keep", 2)
    clock.t = 3
    c.set("new", 3)
    assert c.get("keep") == 2 and c.get("new") == 3 and len(c) == 2


def test_eviction_tie_goes_to_earliest_set():
    clock = Clock()
    c = TTLCache(2, 10, clock=clock)
    c.set("first", 1)
    c.set("second", 2)
    c.set("third", 3)
    assert c.get("first") is None and c.get("second") == 2 and c.get("third") == 3


def test_get_does_not_refresh():
    clock = Clock()
    c = TTLCache(3, 10, clock=clock)
    c.set("a", 1)
    clock.t = 9
    assert c.get("a") == 1
    clock.t = 10
    assert c.get("a") is None


def test_len_and_contains_ignore_expired():
    clock = Clock()
    c = TTLCache(10, 5, clock=clock)
    for i in range(4):
        c.set(i, i, ttl=i + 1)
    clock.t = 2.5
    assert len(c) == 2 and 0 not in c and 1 not in c and 2 in c and 3 in c


def test_delete():
    c = TTLCache(2, 10, clock=Clock())
    c.set("a", 1)
    c.delete("a")
    c.delete("missing")
    assert c.get("a") is None and len(c) == 0


def test_stores_none_and_falsy_values():
    c = TTLCache(3, 10, clock=Clock())
    c.set("z", 0)
    c.set("n", None)
    assert c.get("z", "default") == 0 and "n" in c


@pytest.mark.parametrize("max_size, ttl", [(0, 1), (-1, 1), (1, 0), (1, -5)])
def test_invalid(max_size, ttl):
    with pytest.raises(ValueError):
        TTLCache(max_size, ttl, clock=Clock())
