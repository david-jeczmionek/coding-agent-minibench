import copy

from solution import merge_config


def test_example():
    out = merge_config({"a": 1, "db": {"host": "x", "port": 1}}, {"db": {"port": 2}, "a": None})
    assert out == {"db": {"host": "x", "port": 2}}


def test_inputs_not_modified():
    base = {"a": 1, "db": {"host": "x", "opts": {"ssl": True}}, "tags": ["t"]}
    override = {"db": {"opts": {"ssl": False}, "user": "u"}, "a": None, "new": {"k": [1]}}
    b0, o0 = copy.deepcopy(base), copy.deepcopy(override)
    merge_config(base, override)
    assert base == b0 and override == o0


def test_result_shares_nothing_with_inputs():
    base = {"db": {"host": "x"}, "untouched": {"deep": [1, 2]}, "tags": ["a"]}
    override = {"extra": {"list": [3]}, "plugins": ["p1"]}
    out = merge_config(base, override)
    out["db"]["host"] = "changed"
    out["untouched"]["deep"].append(99)
    out["tags"].append("b")
    out["extra"]["list"].append(4)
    out["plugins"].append("p2")
    assert base == {"db": {"host": "x"}, "untouched": {"deep": [1, 2]}, "tags": ["a"]}
    assert override == {"extra": {"list": [3]}, "plugins": ["p1"]}


def test_delete_missing_key_is_fine():
    assert merge_config({"a": 1}, {"zzz": None}) == {"a": 1}


def test_nested_delete():
    assert merge_config({"db": {"host": "x", "port": 1}}, {"db": {"port": None, "gone": None}}) == {"db": {"host": "x"}}


def test_lists_replaced_not_merged():
    assert merge_config({"tags": [1, 2]}, {"tags": [3]}) == {"tags": [3]}


def test_dict_replaces_scalar_and_scalar_replaces_dict():
    assert merge_config({"a": 1, "b": {"x": 1}}, {"a": {"y": 2}, "b": 5}) == {"a": {"y": 2}, "b": 5}


def test_only_base_returns_equal_copy():
    base = {"a": {"b": [1]}}
    out = merge_config(base)
    assert out == base and out is not base and out["a"] is not base["a"]


def test_default_argument_not_shared_between_calls():
    first = merge_config({"a": 1})
    first["x"] = 1
    assert merge_config({"b": 2}) == {"b": 2}


def test_falsy_values_are_not_deletions():
    assert merge_config({"a": 1, "b": 2, "c": 3}, {"a": 0, "b": "", "c": False}) == {"a": 0, "b": "", "c": False}


def test_deep_three_levels():
    base = {"l1": {"l2": {"l3": 1, "keep": 2}}}
    assert merge_config(base, {"l1": {"l2": {"l3": 9}}}) == {"l1": {"l2": {"l3": 9, "keep": 2}}}
