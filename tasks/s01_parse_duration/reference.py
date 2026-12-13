import re

_UNITS = {"d": 86400, "h": 3600, "m": 60, "s": 1}
_ORDER = "dhms"
_PART = re.compile(r"(\d+)([a-z]+)")
_SEP = re.compile(r"[\s,]*")


def parse_duration(text: str) -> int:
    s = text.strip().lower()
    if not s:
        raise ValueError("empty duration")
    total, last, pos = 0, -1, 0
    while pos < len(s):
        m = _PART.match(s, pos)
        if not m:
            raise ValueError(f"cannot parse {text!r}")
        number, unit = m.groups()
        if unit not in _UNITS:
            raise ValueError(f"unknown unit {unit!r}")
        idx = _ORDER.index(unit)
        if idx <= last:
            raise ValueError("units must appear once, in the order d, h, m, s")
        last = idx
        total += int(number) * _UNITS[unit]
        pos = _SEP.match(s, m.end()).end()
    return total
