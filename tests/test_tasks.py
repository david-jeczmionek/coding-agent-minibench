"""Every task is well-formed: the reference passes, the stubs and given code fail."""

import ast
from concurrent.futures import ThreadPoolExecutor

import pytest

from minibench.tasks import (
    CATEGORIES,
    DIFFICULTIES,
    RULE_KINDS,
    always_equal_stub,
    load_tasks,
    raise_everything_stub,
    stub_for,
)
from minibench.validate import _test_names, prompt_examples, validate_task

TASKS = load_tasks()


def test_task_count_and_tags():
    assert 25 <= len(TASKS) <= 30
    assert {t.category for t in TASKS} == set(CATEGORIES)
    assert {t.difficulty for t in TASKS} == set(DIFFICULTIES)
    assert len({t.id for t in TASKS}) == len(TASKS)


def test_prompts_have_examples_and_no_placeholders():
    for t in TASKS:
        assert "{{" not in t.prompt and ">>>" in t.prompt, t.id
        if t.given:
            assert t.given.strip().splitlines()[0] in t.prompt, t.id


def test_every_hidden_test_is_tagged_with_one_rule_kind():
    for t in TASKS:
        tagged = dict(t.test_rules)
        assert set(tagged) == _test_names(t.test_hidden), t.id
        assert set(tagged.values()) <= set(RULE_KINDS), t.id
        # the public tests are the prompt's examples, and only they are tagged "example"
        assert {n for n, k in tagged.items() if k == "example"} == _test_names(t.test_public), t.id


def test_stub_keeps_interface():
    stub = stub_for("class A:\n    def f(self):\n        return 1\n\ndef g(x):\n    return x\n")
    assert "class A" in stub and "def g(x)" in stub and "return None" in stub


SOURCE = (
    "class A:\n    def __init__(self, x):\n        self.x = x\n\n"
    "    def f(self):\n        return 1\n\n"
    "def g(x):\n    return x\n"
)


def test_always_equal_stub_equals_anything_and_has_no_logic():
    ns: dict = {}
    exec(always_equal_stub(SOURCE), ns)
    a = ns["A"](5)
    assert not hasattr(a, "x")
    assert a.f() == 1 and a.f() == "x" and ns["g"](3) == [3]
    assert (ns["g"](3) != 4) is False


def test_raise_everything_stub_raises_one_exception_of_every_usual_type():
    ns: dict = {}
    exec(raise_everything_stub(SOURCE), ns)
    for call in (lambda: ns["A"](5), lambda: ns["g"](3)):
        with pytest.raises(Exception) as info:
            call()
        for exc in (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError):
            assert isinstance(info.value, exc)


def _helpers(tree: ast.Module) -> dict[str, str]:
    return {
        n.name: ast.unparse(n)
        for n in tree.body
        if isinstance(n, ast.FunctionDef)
        and not n.name.startswith("test")
        and n.name in ("same", "_types_match", "raises_only")
    }


def test_hidden_tests_compare_through_the_type_checking_helpers():
    # A bare `assert result == expected` passes an object whose __eq__ always returns True, and a
    # bare pytest.raises passes one exception class that inherits from every usual error.
    copies = set()
    for t in TASKS:
        tree = ast.parse(t.test_hidden)
        helpers = _helpers(tree)
        assert set(helpers) == {"same", "_types_match", "raises_only"}, t.id
        copies.add(tuple(sorted(helpers.items())))
        for node in ast.walk(tree):
            if isinstance(node, ast.Assert) and isinstance(node.test, ast.Compare):
                assert not isinstance(node.test.ops[0], ast.Eq), (t.id, ast.unparse(node))
            if isinstance(node, ast.Attribute) and node.attr == "raises":
                assert ast.unparse(node) == "pytest.raises", (t.id, ast.unparse(node))
        raises = [
            n
            for n in ast.walk(tree)
            if isinstance(n, ast.Call) and ast.unparse(n.func) == "pytest.raises"
        ]
        assert len(raises) == 1, t.id  # the one inside raises_only
    assert len(copies) == 1  # every task carries the same copy of the helpers


@pytest.fixture(scope="module")
def validation():
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(validate_task, TASKS))


def test_prompt_examples_hold_when_checked_in_threads():
    # Validation runs tasks in a thread pool, and doctest swaps sys.stdout while it runs: without
    # the lock in prompt_examples, examples pick up each other's output ("Got nothing").
    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(prompt_examples, TASKS * 4))
    bad = [t.id for t, (n, failures) in zip(TASKS * 4, results, strict=True) if not n or failures]
    assert not bad, bad


def test_every_task_validates(validation):
    bad = {r["id"]: r["problems"] for r in validation if not r["ok"]}
    assert not bad, bad
