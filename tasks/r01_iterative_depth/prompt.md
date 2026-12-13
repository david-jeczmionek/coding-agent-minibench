Refactor the function below so that it returns exactly the same results without recursion. It must work on structures nested 100,000 levels deep, where this version raises `RecursionError`, and stay fast on wide structures (hundreds of thousands of elements). Keep the name, the signature and the behaviour for every input (including which types count as containers). Inputs never contain reference cycles.

```python
{{given}}
```

Examples:
```python
>>> max_depth([1, [2, {"a": [3]}], []])
4
>>> max_depth("text"), max_depth({}), max_depth((1, [2]))
(0, 1, 0)
```
