import re

_VERSION = re.compile(
    r"(0|[1-9]\d*)\.(0|[1-9]\d*)\.(0|[1-9]\d*)"
    r"(?:-([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?"
    r"(?:\+([0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*))?")


def _parse(version: str):
    m = _VERSION.fullmatch(version)
    if not m:
        raise ValueError(f"invalid version: {version!r}")
    major, minor, patch, pre, _build = m.groups()
    ids = []
    for ident in (pre.split(".") if pre is not None else []):
        if re.fullmatch(r"[0-9]+", ident):
            if len(ident) > 1 and ident[0] == "0":
                raise ValueError(f"leading zero in {ident!r}")
            ids.append((0, int(ident), ""))
        else:
            ids.append((1, 0, ident))
    return (int(major), int(minor), int(patch)), ids


def _cmp(x, y) -> int:
    return (x > y) - (x < y)


def compare_versions(a: str, b: str) -> int:
    (core_a, pre_a), (core_b, pre_b) = _parse(a), _parse(b)
    if core_a != core_b:
        return _cmp(core_a, core_b)
    if not pre_a or not pre_b:
        return _cmp(not pre_a, not pre_b)
    for x, y in zip(pre_a, pre_b):
        if x != y:
            return _cmp(x, y)
    return _cmp(len(pre_a), len(pre_b))
