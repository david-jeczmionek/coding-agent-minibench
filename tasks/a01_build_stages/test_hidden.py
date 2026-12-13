import pytest

from solution import CycleError, build_stages


def test_example():
    deps = {"app": ["lib", "requests"], "lib": ["core"], "core": [], "cli": ["core"]}
    assert build_stages(deps) == [["core"], ["cli", "lib"], ["app"]]


def test_empty():
    assert build_stages({}) == []


def test_all_independent_sorted():
    assert build_stages({"b": [], "a": ["numpy"], "c": []}) == [["a", "b", "c"]]


def test_diamond():
    deps = {"top": ["left", "right"], "left": ["base"], "right": ["base"], "base": []}
    assert build_stages(deps) == [["base"], ["left", "right"], ["top"]]


def test_stage_waits_for_slowest_dependency():
    deps = {"d": ["a", "c"], "c": ["b"], "b": ["a"], "a": []}
    assert build_stages(deps) == [["a"], ["b"], ["c"], ["d"]]


def test_duplicate_dependencies():
    assert build_stages({"x": ["y", "y"], "y": []}) == [["y"], ["x"]]


def test_cycle_reports_blocked_packages():
    deps = {"a": ["b"], "b": ["a"], "c": ["a"], "d": [], "e": ["d"]}
    with pytest.raises(CycleError) as info:
        build_stages(deps)
    assert info.value.packages == ["a", "b", "c"]


def test_self_dependency_is_a_cycle():
    with pytest.raises(CycleError) as info:
        build_stages({"a": ["a"], "b": []})
    assert info.value.packages == ["a"]


def test_cycle_error_is_value_error():
    assert issubclass(CycleError, ValueError)
    with pytest.raises(ValueError):
        build_stages({"x": ["y"], "y": ["z"], "z": ["x"]})


def test_does_not_mutate_input():
    deps = {"a": ["b"], "b": []}
    build_stages(deps)
    assert deps == {"a": ["b"], "b": []}


def test_long_chain():
    n = 1500
    deps = {f"p{i:04d}": [f"p{i - 1:04d}"] if i else [] for i in range(n)}
    stages = build_stages(deps)
    assert len(stages) == n and stages[0] == ["p0000"] and stages[-1] == [f"p{n - 1:04d}"]
