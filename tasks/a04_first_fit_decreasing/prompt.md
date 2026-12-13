Write `pack(items: dict[str, float], capacity: float) -> list[list[str]]` that packs named items into bins with the first-fit-decreasing rule.

- Process items from the largest size to the smallest; items of equal size in alphabetical order of their names.
- Put each item into the first bin, in the order bins were opened, where it still fits. An item fits when the bin's current total plus its size is at most `capacity + 1e-9` (the tolerance absorbs float rounding). If it fits nowhere, open a new bin.
- Return the bins in the order they were opened, each a list of item names in the order they were added. No items gives `[]`. `items` is not modified.
- Raise `ValueError` if `capacity <= 0`, any size is negative, or any size is larger than `capacity`.

Example:
```python
>>> pack({"a": 4, "b": 8, "c": 1, "d": 4, "e": 2, "f": 1}, capacity=10)
[['b', 'e'], ['a', 'd', 'c', 'f']]
```
