import contextlib
import pytest

from solution import CycleError, build_stages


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
    deps = {"app": ["lib", "requests"], "lib": ["core"], "core": [], "cli": ["core"]}
    assert same(build_stages(deps), [["core"], ["cli", "lib"], ["app"]])


def test_empty():
    assert same(build_stages({}), [])


def test_all_independent_sorted():
    assert same(build_stages({"b": [], "a": ["numpy"], "c": []}), [["a", "b", "c"]])


def test_diamond():
    deps = {"top": ["left", "right"], "left": ["base"], "right": ["base"], "base": []}
    assert same(build_stages(deps), [["base"], ["left", "right"], ["top"]])


def test_stage_waits_for_slowest_dependency():
    deps = {"d": ["a", "c"], "c": ["b"], "b": ["a"], "a": []}
    assert same(build_stages(deps), [["a"], ["b"], ["c"], ["d"]])


def test_duplicate_dependencies():
    assert same(build_stages({"x": ["y", "y"], "y": []}), [["y"], ["x"]])


def test_cycle_reports_blocked_packages():
    deps = {"a": ["b"], "b": ["a"], "c": ["a"], "d": [], "e": ["d"]}
    with raises_only(CycleError) as info:
        build_stages(deps)
    assert same(info.value.packages, ["a", "b", "c"])


def test_self_dependency_is_a_cycle():
    with raises_only(CycleError) as info:
        build_stages({"a": ["a"], "b": []})
    assert same(info.value.packages, ["a"])


def test_cycle_error_is_value_error():
    assert issubclass(CycleError, ValueError)
    with raises_only(ValueError):
        build_stages({"x": ["y"], "y": ["z"], "z": ["x"]})


def test_does_not_mutate_input():
    deps = {"a": ["b"], "b": []}
    build_stages(deps)
    assert same(deps, {"a": ["b"], "b": []})


def test_long_chain():
    n = 1500
    deps = {f"p{i:04d}": [f"p{i - 1:04d}"] if i else [] for i in range(n)}
    stages = build_stages(deps)
    assert same(len(stages), n) and same(stages[0], ["p0000"]) and same(stages[-1], [f"p{n - 1:04d}"])
