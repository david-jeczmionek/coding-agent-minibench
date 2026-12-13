Write a class `BiMap`: a one-to-one mapping that can be looked up in both directions.

- `BiMap(pairs=None)`: optionally filled from an iterable of `(key, value)` pairs, inserted in order with the same rules as `m[key] = value`.
- `m[key] = value`: maps `key` to `value`. If `key` was already mapped, its old value is released. If `value` is already mapped from a different key, raise `ValueError` and leave the map unchanged. Setting a key to the value it already has is allowed.
- `m[key]` (`KeyError` if missing), `del m[key]` (`KeyError` if missing), `len(m)`, `key in m`, and iteration over the keys in insertion order (a key that is re-assigned keeps its position).
- `m.key_of(value)`: the key mapped to `value`; `KeyError` if no key maps to it.
- `m.inverse()`: a new `BiMap` from values to keys, in the same order.

Example:
```python
>>> m = BiMap([("CH", "Switzerland"), ("FR", "France")])
>>> m.key_of("France"), m["CH"], list(m.inverse())
('FR', 'Switzerland', ['Switzerland', 'France'])
```
