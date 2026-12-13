The function below should flatten nested lists and tuples into a single list, in order, keeping every other object (strings, bytes, dicts, sets, numbers, None, ...) as a single element. It crashes on strings and also splits up objects it should keep whole. Fix it.

Keep the name and the signature. `items` is a list or a tuple. The fixed version must also handle nesting deeper than Python's recursion limit (for example 10,000 levels) and must not modify its input.

```python
{{given}}
```

Examples of the correct behaviour:
```python
>>> flatten([1, [2, (3, "ab")], [[4]]])
[1, 2, 3, 'ab', 4]
>>> flatten([{"k": 1}, [b"xy", {5}]])
[{'k': 1}, b'xy', {5}]
```
