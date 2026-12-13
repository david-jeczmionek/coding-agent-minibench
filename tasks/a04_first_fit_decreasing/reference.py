EPS = 1e-9


def pack(items: dict[str, float], capacity: float) -> list[list[str]]:
    if capacity <= 0:
        raise ValueError("capacity must be positive")
    for name, size in items.items():
        if size < 0 or size > capacity + EPS:
            raise ValueError(f"item {name!r} has invalid size {size}")
    bins: list[list[str]] = []
    totals: list[float] = []
    for name, size in sorted(items.items(), key=lambda kv: (-kv[1], kv[0])):
        for i, total in enumerate(totals):
            if total + size <= capacity + EPS:
                bins[i].append(name)
                totals[i] += size
                break
        else:
            bins.append([name])
            totals.append(size)
    return bins
