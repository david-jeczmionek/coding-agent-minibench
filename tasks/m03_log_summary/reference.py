import re
from collections import Counter
from datetime import datetime, timezone

_LINE = re.compile(r"(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})Z (DEBUG|INFO|WARNING|ERROR) ([a-z0-9_.-]+): (.+)")


def parse_line(line: str):
    m = _LINE.fullmatch(line.rstrip())
    if not m:
        return None
    stamp, level, component, message = m.groups()
    try:
        time = datetime.strptime(stamp, "%Y-%m-%dT%H:%M:%S").replace(tzinfo=timezone.utc)
    except ValueError:
        return None
    return {"time": time, "level": level, "component": component, "message": message}


def summarize(lines) -> dict:
    total = malformed = 0
    levels, errors = Counter(), Counter()
    first = last = None
    for line in lines:
        if not line.strip():
            continue
        rec = parse_line(line)
        if rec is None:
            malformed += 1
            continue
        total += 1
        levels[rec["level"]] += 1
        if rec["level"] == "ERROR":
            errors[rec["component"]] += 1
        first = rec["time"] if first is None or rec["time"] < first else first
        last = rec["time"] if last is None or rec["time"] > last else last

    def fmt(t):
        return t.strftime("%Y-%m-%dT%H:%M:%SZ") if t else None

    return {"total": total, "malformed": malformed, "by_level": dict(levels),
            "errors_by_component": dict(errors), "first": fmt(first), "last": fmt(last)}
