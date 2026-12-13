from solution import compare_versions


def test_example_prerelease_lower():
    assert compare_versions("1.0.0-alpha", "1.0.0") == -1


def test_example_numeric_identifiers():
    assert compare_versions("1.0.0-beta.11", "1.0.0-beta.2") == 1
