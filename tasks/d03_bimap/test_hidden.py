import contextlib
import pytest

from solution import BiMap


def same(result, expected):
    """`result == expected`, and `result` has the expected type at every level, so an object that
    compares equal to anything fails. int and float count as one type, and so do set and
    frozenset; True and False must be bools and None must be None."""
    shape = expected
    if type(expected).__module__.startswith("_pytest"):  # pytest.approx(...)
        shape = expected.expected
    return _types_match(result, shape) and result == expected


def _types_match(result, expected):
    if isinstance(expected, bool) or expected is None:
        return result is expected
    for family in ((int, float), (set, frozenset)):
        if isinstance(expected, family):
            return isinstance(result, family) and not isinstance(result, bool)
    if not isinstance(result, type(expected)):
        return False
    if isinstance(expected, dict):
        return result.keys() == expected.keys() and all(
            _types_match(result[k], v) for k, v in expected.items()
        )
    if isinstance(expected, (list, tuple)):
        return len(result) == len(expected) and all(map(_types_match, result, expected))
    return True


_USUAL_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError)


@contextlib.contextmanager
def raises_only(expected, match=None):
    """pytest.raises(expected), and the exception is not also an unrelated usual error: one class
    that inherits from all of them would pass every pytest.raises."""
    with pytest.raises(expected, match=match) as info:
        yield info
    unrelated = tuple(
        e for e in _USUAL_ERRORS if not issubclass(e, expected) and not issubclass(expected, e)
    )
    assert not isinstance(info.value, unrelated), f"{type(info.value).__name__} is too many things"


def test_example():
    m = BiMap([("CH", "Switzerland"), ("FR", "France")])
    assert same((m.key_of("France"), m["CH"], list(m.inverse())), ("FR", "Switzerland", ["Switzerland", "France"]))


def test_empty():
    m = BiMap()
    assert same(len(m), 0) and same(list(m), []) and "x" not in m


def test_reassign_key_releases_old_value():
    m = BiMap([("a", 1)])
    m["a"] = 2
    assert same(m["a"], 2) and same(len(m), 1)
    with raises_only(KeyError):
        m.key_of(1)
    m["b"] = 1
    assert same(m.key_of(1), "b")


def test_duplicate_value_rejected_and_map_unchanged():
    m = BiMap([("a", 1), ("b", 2)])
    with raises_only(ValueError):
        m["b"] = 1
    assert same(m["b"], 2) and same(m.key_of(1), "a") and same(m.key_of(2), "b") and same(len(m), 2)
    with raises_only(ValueError):
        m["c"] = 2
    assert "c" not in m and same(len(m), 2)


def test_same_pair_again_is_fine():
    m = BiMap([("a", 1)])
    m["a"] = 1
    assert same(m["a"], 1) and same(len(m), 1)


def test_constructor_with_duplicate_values():
    with raises_only(ValueError):
        BiMap([("a", 1), ("b", 1)])


def test_delete():
    m = BiMap([("a", 1), ("b", 2)])
    del m["a"]
    assert "a" not in m and same(len(m), 1)
    with raises_only(KeyError):
        m.key_of(1)
    with raises_only(KeyError):
        del m["a"]
    m["c"] = 1
    assert same(m.key_of(1), "c")


def test_missing_lookups():
    m = BiMap([("a", 1)])
    with raises_only(KeyError):
        m["zzz"]
    with raises_only(KeyError):
        m.key_of(99)


def test_insertion_order_kept_on_reassign():
    m = BiMap([("x", 1), ("y", 2), ("z", 3)])
    m["x"] = 10
    assert same(list(m), ["x", "y", "z"])


def test_inverse_is_independent_copy():
    m = BiMap([("a", 1)])
    inv = m.inverse()
    inv[2] = "b"
    assert same(len(m), 1) and "b" not in list(m) and same(inv.key_of("a"), 1) and same(inv[1], "a")


def test_none_and_tuple_keys_values():
    m = BiMap([(None, (1, 2)), ((3,), None)])
    assert same(m[None], (1, 2)) and same(m.key_of(None), (3,))
