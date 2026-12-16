import contextlib

import pytest
import copy

from solution import merge_config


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
    out = merge_config({"a": 1, "db": {"host": "x", "port": 1}}, {"db": {"port": 2}, "a": None})
    assert same(out, {"db": {"host": "x", "port": 2}})


def test_inputs_not_modified():
    base = {"a": 1, "db": {"host": "x", "opts": {"ssl": True}}, "tags": ["t"]}
    override = {"db": {"opts": {"ssl": False}, "user": "u"}, "a": None, "new": {"k": [1]}}
    b0, o0 = copy.deepcopy(base), copy.deepcopy(override)
    merge_config(base, override)
    assert same(base, b0) and same(override, o0)


def test_result_shares_nothing_with_inputs():
    base = {"db": {"host": "x"}, "untouched": {"deep": [1, 2]}, "tags": ["a"]}
    override = {"extra": {"list": [3]}, "plugins": ["p1"]}
    out = merge_config(base, override)
    out["db"]["host"] = "changed"
    out["untouched"]["deep"].append(99)
    out["tags"].append("b")
    out["extra"]["list"].append(4)
    out["plugins"].append("p2")
    assert same(base, {"db": {"host": "x"}, "untouched": {"deep": [1, 2]}, "tags": ["a"]})
    assert same(override, {"extra": {"list": [3]}, "plugins": ["p1"]})


def test_delete_missing_key_is_fine():
    assert same(merge_config({"a": 1}, {"zzz": None}), {"a": 1})


def test_nested_delete():
    assert same(merge_config({"db": {"host": "x", "port": 1}}, {"db": {"port": None, "gone": None}}), {"db": {"host": "x"}})


def test_lists_replaced_not_merged():
    assert same(merge_config({"tags": [1, 2]}, {"tags": [3]}), {"tags": [3]})


def test_dict_replaces_scalar_and_scalar_replaces_dict():
    assert same(merge_config({"a": 1, "b": {"x": 1}}, {"a": {"y": 2}, "b": 5}), {"a": {"y": 2}, "b": 5})


def test_only_base_returns_equal_copy():
    base = {"a": {"b": [1]}}
    out = merge_config(base)
    assert same(out, base) and out is not base and out["a"] is not base["a"]


def test_default_argument_not_shared_between_calls():
    first = merge_config({"a": 1})
    first["x"] = 1
    assert same(merge_config({"b": 2}), {"b": 2})


def test_falsy_values_are_not_deletions():
    assert same(merge_config({"a": 1, "b": 2, "c": 3}, {"a": 0, "b": "", "c": False}), {"a": 0, "b": "", "c": False})


def test_deep_three_levels():
    base = {"l1": {"l2": {"l3": 1, "keep": 2}}}
    assert same(merge_config(base, {"l1": {"l2": {"l3": 9}}}), {"l1": {"l2": {"l3": 9, "keep": 2}}})
