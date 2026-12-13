import itertools

import pytest

from solution import compare_versions

CHAIN = ["0.9.9", "1.0.0-0", "1.0.0-alpha", "1.0.0-alpha.1", "1.0.0-alpha.beta", "1.0.0-beta",
         "1.0.0-beta.2", "1.0.0-beta.11", "1.0.0-rc.1", "1.0.0", "1.0.1", "1.2.0", "1.10.0", "2.0.0"]


def test_example_prerelease_lower():
    assert compare_versions("1.0.0-alpha", "1.0.0") == -1


def test_example_numeric_identifiers():
    assert compare_versions("1.0.0-beta.11", "1.0.0-beta.2") == 1


def test_total_order_of_chain():
    for i, j in itertools.combinations(range(len(CHAIN)), 2):
        assert compare_versions(CHAIN[i], CHAIN[j]) == -1, (CHAIN[i], CHAIN[j])
        assert compare_versions(CHAIN[j], CHAIN[i]) == 1, (CHAIN[j], CHAIN[i])


@pytest.mark.parametrize("a, b", [
    ("1.0.0", "1.0.0"), ("1.0.0+build.5", "1.0.0+other"), ("1.0.0-alpha+001", "1.0.0-alpha"),
    ("0.0.0", "0.0.0+0"),
])
def test_equal_precedence(a, b):
    assert compare_versions(a, b) == 0


@pytest.mark.parametrize("a, b, expected", [
    ("1.0.0-x-y", "1.0.0-x", 1),
    ("1.0.0-alpha-2", "1.0.0-alpha-10", 1),
    ("1.0.0-99999999999999999999", "1.0.0-100", 1),
    ("1.0.0-Beta", "1.0.0-alpha", -1),
    ("10.0.0", "9.99.99", 1),
    ("1.0.0-rc.1+build", "1.0.0", -1),
])
def test_more_orderings(a, b, expected):
    assert compare_versions(a, b) == expected


@pytest.mark.parametrize("bad", [
    "1.0", "1", "01.0.0", "1.02.0", "1.0.0-01", "1.0.0-", "1.0.0+", "v1.0.0", "1.0.0-al pha",
    "1.0.0-alpha..1", "1.0.0+build..1", "1.0.0 ", "", "1.0.0-alpha_1", "-1.0.0",
])
def test_invalid(bad):
    with pytest.raises(ValueError):
        compare_versions(bad, "1.0.0")
    with pytest.raises(ValueError):
        compare_versions("1.0.0", bad)
