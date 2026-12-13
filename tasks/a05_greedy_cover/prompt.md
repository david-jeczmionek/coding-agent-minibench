Write `choose_scenes(target: set[int], scenes: dict[str, set[int]]) -> list[str]` that selects satellite scenes to cover a set of grid cells, using the greedy rule:

- Repeatedly pick the scene that covers the largest number of target cells that are not covered yet. Cells outside the target do not count.
- Ties: the scene with the smaller footprint (fewer cells in total, cells outside the target included) wins; if still tied, the alphabetically first name.
- Stop as soon as every target cell is covered. A scene is never picked twice and never picked if it adds no new target cell.
- Return the scene names in the order they were picked. An empty target gives `[]`. Neither `target` nor `scenes` is modified.
- Raise `ValueError` if the scenes together cannot cover the target; the message must contain the smallest target cell id that no scene covers.

Examples:
```python
>>> choose_scenes({1, 2, 3, 4, 5}, {"A": {1, 2, 3}, "B": {3, 4}, "C": {4, 5}, "D": {1, 2, 3, 4, 5, 6, 7}})
['D']
>>> choose_scenes({1, 2, 3, 4, 5, 6}, {"A": {1, 2, 3}, "B": {4, 5, 6, 7}, "C": {3, 4}})
['A', 'B']
```
