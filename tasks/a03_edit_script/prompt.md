Write two functions about edit scripts that turn a list `a` into a list `b`.

A script is a list of operations applied left to right while a cursor walks over `a`:
- `("keep", x)`: the next item of `a` is `x`; it is kept and the cursor moves on.
- `("delete", x)`: the next item of `a` is `x`; it is dropped and the cursor moves on.
- `("insert", x)`: `x` is added to the output; the cursor does not move.

1. `apply_script(a: list, script: list[tuple]) -> list` applies a script and returns the output. Raise `ValueError` if an operation does not match `a` (wrong item, nothing left to keep or delete, unknown operation name) or if items of `a` are left over at the end.
2. `edit_script(a: list, b: list) -> list[tuple]` returns a script that turns `a` into `b` with the smallest possible number of insert and delete operations. When several shortest scripts exist, any of them is accepted. Items are compared with `==`. Lists may hold a few hundred items.

Examples:
```python
>>> apply_script(list("abc"), [("keep", "a"), ("delete", "b"), ("keep", "c"), ("insert", "d")])
['a', 'c', 'd']
>>> script = edit_script(list("kitten"), list("sitting"))
>>> apply_script(list("kitten"), script) == list("sitting"), sum(op != "keep" for op, _ in script)
(True, 5)
```
