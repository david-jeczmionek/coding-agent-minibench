Write `build_stages(deps: dict[str, list[str]]) -> list[list[str]]` that groups packages into build stages, and an exception class `CycleError`.

- `deps` maps each package to the packages it depends on. A dependency that is not itself a key of `deps` is external and already available.
- Stage 1 holds every package whose dependencies are all external. Each later stage holds every package not yet placed whose dependencies are all external or in earlier stages.
- Packages inside a stage are sorted alphabetically. An empty `deps` gives `[]`.
- `deps` is not modified. Dependency chains can be longer than Python's recursion limit (for example 1,500 packages, each depending on the previous one).
- If some packages can never be built (they are in a dependency cycle, or depend on a package that is), raise `CycleError`. `CycleError` must be a subclass of `ValueError` and have an attribute `packages`: the alphabetically sorted list of all packages that cannot be built.

Example:
```python
>>> build_stages({"app": ["lib", "requests"], "lib": ["core"], "core": [], "cli": ["core"]})
[['core'], ['cli', 'lib'], ['app']]
```
