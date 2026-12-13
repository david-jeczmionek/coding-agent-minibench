Write two functions for run-length encoding of binary masks, given as lists of rows of 0/1 integers.

- `rle_encode(mask: list[list[int]]) -> dict` returns `{"size": [height, width], "counts": [...]}`. Read the mask in column-major order (down the first column, then down the next column to the right). `counts` holds the lengths of the alternating runs of 0s and 1s in that order. The first count is always the number of leading 0s, so it is 0 when the first pixel is 1. An empty mask `[]` gives `{"size": [0, 0], "counts": []}`.
- `rle_decode(rle: dict) -> list[list[int]]` is the inverse. Zero-length runs are allowed anywhere in `counts`.
- `rle_encode` raises `ValueError` if the rows have different lengths or a pixel is not 0 or 1. `rle_decode` raises `ValueError` if a count is negative or the counts do not add up to `height * width`.

Examples:
```python
>>> rle_encode([[0, 1], [1, 1]])
{'size': [2, 2], 'counts': [1, 3]}
>>> rle_decode({"size": [2, 3], "counts": [2, 2, 2]})
[[0, 1, 0], [0, 1, 0]]
```
