Write a class `RingBuffer` that keeps the most recent items up to a fixed capacity.

- `RingBuffer(capacity)`: `capacity` must be a positive `int`, otherwise raise `ValueError`.
- `append(item)`: adds an item; when the buffer is full, the oldest item is dropped first.
- `len(buf)`: the number of stored items. `buf.full` (a read-only property): `True` when `len(buf) == capacity`.
- `buf[i]`: items are indexed from the oldest (`0`) to the newest (`len(buf) - 1`); negative indices count back from the newest (`-1` is the newest). An index out of range raises `IndexError`.
- Iterating over the buffer yields the items from oldest to newest.
- `clear()`: removes all items.

Example:
```python
>>> b = RingBuffer(3)
>>> for x in [1, 2, 3, 4]:
...     b.append(x)
>>> list(b), b[0], b[-1], len(b), b.full
([2, 3, 4], 2, 4, 3, True)
```
