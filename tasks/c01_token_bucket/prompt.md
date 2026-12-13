Write a class `TokenBucket` for rate limiting.

- `TokenBucket(rate: float, capacity: float, clock=time.monotonic)`: tokens are added continuously at `rate` per second, up to `capacity`. The bucket starts full. `clock` is a function with no arguments that returns the current time in seconds; tests pass a fake clock. Raise `ValueError` unless `rate > 0` and `capacity > 0`.
- `allow(cost: float = 1.0) -> bool`: if at least `cost` tokens are available, remove them and return `True`; otherwise return `False` and remove nothing.
- `wait_time(cost: float = 1.0) -> float`: seconds until `cost` tokens will be available (`0.0` if they are available now). It does not consume tokens.
- `tokens`: a read-only property with the current number of tokens.
- `allow` and `wait_time` raise `ValueError` unless `0 < cost <= capacity`.
- If the clock goes backwards, treat the elapsed time as zero (never remove tokens because of it).

Example:
```python
>>> now = [0.0]
>>> b = TokenBucket(rate=2, capacity=5, clock=lambda: now[0])
>>> [b.allow() for _ in range(6)]
[True, True, True, True, True, False]
>>> now[0] = 1.0
>>> b.tokens, b.wait_time(3)
(2.0, 0.5)
```
