def first_at_least(values, target):
    """Index of the first element >= target in the sorted list values, or len(values) if none."""
    lo, hi = 0, len(values) - 1
    while lo < hi:
        mid = (lo + hi) // 2
        if values[mid] < target:
            lo = mid
        else:
            hi = mid - 1
    return lo
