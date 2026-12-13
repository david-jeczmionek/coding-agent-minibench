Refactor the converter below into a table-driven design and extend it.

- Keep `to_metres(value, unit)` with the same results for the existing units (`m`, `km`, `cm`, `mi`, `ft`) and the same `ValueError` (message containing the unit name) for unknown units.
- Add `register_unit(name: str, metres_per_unit: float)` to add a new unit or replace an existing one. Raise `ValueError` if `metres_per_unit <= 0` or if `name == "m"` (the base unit cannot be redefined).
- Add `convert(value, from_unit, to_unit)` that converts between any two known units (`ValueError` for an unknown unit).
- Unit names are case-sensitive. All three functions live at module level and share one registry.

```python
{{given}}
```

Examples:
```python
>>> register_unit("nmi", 1852)
>>> to_metres(2, "nmi"), convert(1, "nmi", "km")
(3704, 1.852)
```
