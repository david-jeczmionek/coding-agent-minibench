import pytest

from solution import BiMap


def test_example():
    m = BiMap([("CH", "Switzerland"), ("FR", "France")])
    assert (m.key_of("France"), m["CH"], list(m.inverse())) == ("FR", "Switzerland", ["Switzerland", "France"])


def test_empty():
    m = BiMap()
    assert len(m) == 0 and list(m) == [] and "x" not in m


def test_reassign_key_releases_old_value():
    m = BiMap([("a", 1)])
    m["a"] = 2
    assert m["a"] == 2 and len(m) == 1
    with pytest.raises(KeyError):
        m.key_of(1)
    m["b"] = 1
    assert m.key_of(1) == "b"


def test_duplicate_value_rejected_and_map_unchanged():
    m = BiMap([("a", 1), ("b", 2)])
    with pytest.raises(ValueError):
        m["b"] = 1
    assert m["b"] == 2 and m.key_of(1) == "a" and m.key_of(2) == "b" and len(m) == 2
    with pytest.raises(ValueError):
        m["c"] = 2
    assert "c" not in m and len(m) == 2


def test_same_pair_again_is_fine():
    m = BiMap([("a", 1)])
    m["a"] = 1
    assert m["a"] == 1 and len(m) == 1


def test_constructor_with_duplicate_values():
    with pytest.raises(ValueError):
        BiMap([("a", 1), ("b", 1)])


def test_delete():
    m = BiMap([("a", 1), ("b", 2)])
    del m["a"]
    assert "a" not in m and len(m) == 1
    with pytest.raises(KeyError):
        m.key_of(1)
    with pytest.raises(KeyError):
        del m["a"]
    m["c"] = 1
    assert m.key_of(1) == "c"


def test_missing_lookups():
    m = BiMap([("a", 1)])
    with pytest.raises(KeyError):
        m["zzz"]
    with pytest.raises(KeyError):
        m.key_of(99)


def test_insertion_order_kept_on_reassign():
    m = BiMap([("x", 1), ("y", 2), ("z", 3)])
    m["x"] = 10
    assert list(m) == ["x", "y", "z"]


def test_inverse_is_independent_copy():
    m = BiMap([("a", 1)])
    inv = m.inverse()
    inv[2] = "b"
    assert len(m) == 1 and "b" not in list(m) and inv.key_of("a") == 1 and inv[1] == "a"


def test_none_and_tuple_keys_values():
    m = BiMap([(None, (1, 2)), ((3,), None)])
    assert m[None] == (1, 2) and m.key_of(None) == (3,)
