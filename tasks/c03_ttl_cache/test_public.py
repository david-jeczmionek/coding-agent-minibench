from solution import TTLCache


def test_example():
    now = [0.0]
    c = TTLCache(max_size=2, ttl=10, clock=lambda: now[0])
    c.set("a", 1)
    c.set("b", 2, ttl=5)
    c.set("c", 3)
    assert (c.get("a"), c.get("b"), c.get("c")) == (1, None, 3)
