Write a class `TTLCache`: a key-value cache whose entries expire, with a maximum number of entries.

- `TTLCache(max_size: int, ttl: float, clock=time.monotonic)`: raise `ValueError` unless `max_size >= 1` and `ttl > 0`. `clock` returns the current time in seconds; tests pass a fake clock.
- `set(key, value, ttl=None)`: stores the value with the cache's `ttl`, or with the given per-entry `ttl`. An entry set at time `t` with time-to-live `d` expires at `t + d`; it is expired when `clock() >= t + d`. Setting a key that is already stored (and not expired) replaces its value and expiry and never evicts anything.
- When a new key is set while the cache holds `max_size` unexpired entries, the entry that expires soonest is evicted (ties: the one that was set earliest). Expired entries never count towards `max_size`.
- `get(key, default=None)`: the value if the key is stored and not expired, otherwise `default`. Reading does not change the expiry.
- `delete(key)`: removes the key; no error if it is missing.
- `len(cache)` counts unexpired entries only; `key in cache` is `True` only for unexpired entries.

Example:
```python
>>> now = [0.0]
>>> c = TTLCache(max_size=2, ttl=10, clock=lambda: now[0])
>>> c.set("a", 1); c.set("b", 2, ttl=5); c.set("c", 3)   # cache full: "b" expires first and is evicted
>>> c.get("a"), c.get("b"), c.get("c")
(1, None, 3)
```
