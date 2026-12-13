The function below merges two configuration dicts but has several bugs: it modifies its input, fails when deleting a key that is not there, and the result shares nested objects with the inputs. Fix it so that it does what its docstring says.

Requirements:
- Keep the name and the signature (`override` is optional).
- Nested dicts are merged recursively. Any other value in `override` (including lists) replaces the value in `base`.
- `None` in `override` deletes the key from the result, at any level; deleting a key that does not exist is not an error.
- Neither input is modified, and the result shares no dict or list with either input (changing the result later must not change `base` or `override`).
- Calling it with only `base` returns an equal copy.

```python
{{given}}
```

Example of the correct behaviour:
```python
>>> merge_config({"a": 1, "db": {"host": "x", "port": 1}}, {"db": {"port": 2}, "a": None})
{'db': {'host': 'x', 'port': 2}}
```
