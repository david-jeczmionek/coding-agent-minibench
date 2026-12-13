Write `compare_versions(a: str, b: str) -> int` that compares two Semantic Versioning 2.0.0 strings by precedence and returns -1 if a < b, 0 if they have equal precedence, and 1 if a > b.

- A version is `MAJOR.MINOR.PATCH`, optionally followed by `-PRERELEASE`, optionally followed by `+BUILD`. MAJOR, MINOR and PATCH are non-negative integers without leading zeros (`0` itself is fine).
- PRERELEASE and BUILD are non-empty dot-separated lists of non-empty identifiers made of `[0-9A-Za-z-]`. In PRERELEASE, an identifier made only of digits must not have leading zeros.
- BUILD is ignored for precedence.
- Precedence: compare MAJOR, MINOR and PATCH numerically. A version with a pre-release has lower precedence than the same version without one. Two pre-releases are compared identifier by identifier from left to right: identifiers made only of digits are compared numerically, others in ASCII order, and a numeric identifier is always lower than a non-numeric one. If all shared identifiers are equal, the shorter list has lower precedence.
- Raise `ValueError` if either string is not a valid version.

Examples:
```python
>>> compare_versions("1.0.0-alpha", "1.0.0")
-1
>>> compare_versions("1.0.0-beta.11", "1.0.0-beta.2")
1
```
