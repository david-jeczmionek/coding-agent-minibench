The function below is correct but takes O(n^2) time. Rewrite it to run in O(n log n) so that 200,000 values take well under a few seconds.

Constraints:
- Exactly the same result as the original for every input: ints, floats, negative numbers, duplicates, and any `max_diff` (a negative `max_diff` gives 0). For floats, a pair counts exactly when the original expression `abs(values[i] - values[j]) <= max_diff` is true.
- Do not modify the input list. Keep the name and the signature.

```python
{{given}}
```

Examples:
```python
>>> count_close_pairs([1, 5, 3, 3], 2)
5
>>> count_close_pairs([0.1, 0.4], 0.3)
0
```
