import math


def variance(values, ddof: int = 1):
    """Welford's online algorithm: one pass, no catastrophic cancellation."""
    n, mean, m2 = 0, 0.0, 0.0
    for x in values:
        x = float(x)
        if not math.isfinite(x):
            raise ValueError("values must be finite")
        n += 1
        delta = x - mean
        mean += delta / n
        m2 += delta * (x - mean)
    if n - ddof <= 0:
        return None
    return m2 / (n - ddof)
