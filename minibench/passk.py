"""pass@k with the unbiased estimator of Chen et al. (2021) and bootstrap intervals over tasks.

With n samples per task of which c pass, the probability that at least one of k samples drawn
without replacement passes is 1 - C(n - c, k) / C(n, k). Averaging that over tasks is unbiased for
pass@k, unlike the naive "fraction of tasks where one of the first k passed".
"""

from __future__ import annotations

import random
from math import comb


def pass_at_k(n: int, c: int, k: int) -> float:
    """Unbiased pass@k estimate (Chen et al., 2021) from `n` samples of which `c` passed."""
    if not 0 <= c <= n:
        raise ValueError("need 0 <= c <= n")
    if k > n:
        raise ValueError(f"pass@{k} needs at least {k} samples, got {n}")
    if n - c < k:
        return 1.0
    return 1.0 - comb(n - c, k) / comb(n, k)


def mean_pass_at_k(counts: list[tuple[int, int]], k: int) -> float:
    """counts: (n, c) per task."""
    return sum(pass_at_k(n, c, k) for n, c in counts) / len(counts)


def bootstrap_ci(
    values: list[float], n_boot: int = 10_000, alpha: float = 0.05, seed: int = 0
) -> tuple[float, float]:
    """Percentile interval of the mean, resampling tasks with replacement. The tasks are the unit
    of variation: with ~30 tasks this interval is wide, which is the honest answer."""
    rng = random.Random(seed)
    m = len(values)
    means = sorted(sum(values[rng.randrange(m)] for _ in range(m)) / m for _ in range(n_boot))
    lo = means[int(alpha / 2 * n_boot)]
    hi = means[min(n_boot - 1, int((1 - alpha / 2) * n_boot))]
    return lo, hi


def paired_bootstrap_diff(
    a: list[float], b: list[float], n_boot: int = 10_000, seed: int = 0
) -> tuple[float, float, float]:
    """Mean of b - a over tasks with a 95 % percentile interval (same task resampled for both)."""
    diffs = [y - x for x, y in zip(a, b, strict=False)]
    lo, hi = bootstrap_ci(diffs, n_boot=n_boot, seed=seed)
    return sum(diffs) / len(diffs), lo, hi
