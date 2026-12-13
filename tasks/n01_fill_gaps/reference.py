import math


def _missing(v) -> bool:
    return v is None or (isinstance(v, float) and math.isnan(v))


def fill_gaps(values, max_gap):
    if max_gap < 0:
        raise ValueError("max_gap must be >= 0")
    out = [None if _missing(v) else v for v in values]
    i = 0
    while i < len(out):
        if out[i] is not None:
            i += 1
            continue
        j = i
        while j < len(out) and out[j] is None:
            j += 1
        left, right = i - 1, j
        if left >= 0 and right < len(out) and j - i <= max_gap:
            a, b = out[left], out[right]
            for k in range(i, j):
                out[k] = a + (b - a) * (k - left) / (right - left)
        i = j
    return out
