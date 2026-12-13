"""Every task is well-formed: reference passes, stub and given code fail (see minibench.validate)."""
from concurrent.futures import ThreadPoolExecutor

import pytest

from minibench.tasks import CATEGORIES, DIFFICULTIES, load_tasks, stub_for
from minibench.validate import validate_task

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


def test_stub_keeps_interface():
    stub = stub_for("class A:\n    def f(self):\n        return 1\n\ndef g(x):\n    return x\n")
    assert "class A" in stub and "def g(x)" in stub and "return None" in stub


@pytest.fixture(scope="module")
def validation():
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(validate_task, TASKS))


def test_every_task_validates(validation):
    bad = {r["id"]: r["problems"] for r in validation if not r["ok"]}
    assert not bad, bad
