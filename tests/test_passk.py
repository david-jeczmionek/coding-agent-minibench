from math import comb

import pytest

from minibench.passk import bootstrap_ci, mean_pass_at_k, paired_bootstrap_diff, pass_at_k


@pytest.mark.parametrize(
    "n, c, k, expected",
    [
        (10, 0, 1, 0.0),
        (10, 10, 1, 1.0),
        (10, 3, 1, 0.3),
        (5, 2, 1, 0.4),
        (10, 3, 5, 1 - comb(7, 5) / comb(10, 5)),
        (10, 1, 10, 1.0),
        (5, 1, 5, 1.0),
        (10, 6, 5, 1.0),
    ],
)
def test_known_values(n, c, k, expected):
    assert pass_at_k(n, c, k) == pytest.approx(expected)


def test_value_for_n10_c3_k5():
    # 1 - C(7,5)/C(10,5) = 1 - 21/252
    assert pass_at_k(10, 3, 5) == pytest.approx(231 / 252)


def test_matches_brute_force_enumeration():
    from itertools import combinations

    n, c = 6, 2
    outcomes = [1] * c + [0] * (n - c)
    for k in range(1, n + 1):
        subsets = list(combinations(outcomes, k))
        assert pass_at_k(n, c, k) == pytest.approx(sum(any(s) for s in subsets) / len(subsets))


def test_monotone_in_k():
    vals = [pass_at_k(10, 2, k) for k in range(1, 11)]
    assert vals == sorted(vals)


def test_invalid():
    with pytest.raises(ValueError):
        pass_at_k(5, 2, 6)
    with pytest.raises(ValueError):
        pass_at_k(5, 6, 1)


def test_mean_over_tasks():
    assert mean_pass_at_k([(4, 0), (4, 4), (4, 2)], 1) == pytest.approx(0.5)


def test_bootstrap_contains_mean_and_is_deterministic():
    values = [1.0] * 10 + [0.0] * 20
    lo, hi = bootstrap_ci(values, n_boot=2000, seed=3)
    assert lo < 1 / 3 < hi and (lo, hi) == bootstrap_ci(values, n_boot=2000, seed=3)
    assert bootstrap_ci([0.5] * 8, n_boot=500) == (0.5, 0.5)


def test_paired_difference():
    mean, lo, hi = paired_bootstrap_diff([0, 0, 1, 1], [1, 0, 1, 1], n_boot=2000)
    assert mean == pytest.approx(0.25) and lo <= 0.25 <= hi
