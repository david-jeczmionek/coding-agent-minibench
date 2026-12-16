"""Loads the benchmark tasks from tasks/<id>/.

Each task directory holds:
  task.json        id, title, category, difficulty, entry_points, timeout_s, and test_rules: the
                   kind of prompt rule (RULE_KINDS) that each hidden test function checks
  prompt.md        what the model sees: spec, signature, 1-2 examples
                   ({{given}} is replaced by given.py)
  reference.py     a solution that passes every hidden test
  test_public.py   the prompt examples as pytest tests (the only feedback repair rounds get)
  test_hidden.py   the scoring tests: the examples plus edge cases
  given.py         only for fix-the-bug and refactor tasks: the code the prompt asks to change
"""

from __future__ import annotations

import ast
import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TASKS_DIR = ROOT / "tasks"
CATEGORIES = (
    "string parsing",
    "algorithms",
    "data structures",
    "numeric edge cases",
    "class/API design",
    "fix the bug",
    "refactor with constraints",
    "multi-function",
)
DIFFICULTIES = ("easy", "medium", "hard")
# What a hidden test checks, as stated in the prompt: one of its worked examples, the main
# behaviour on ordinary input, an edge case (empty input, ties, boundaries, NULL-like values), the
# error raised for invalid input, that inputs are not modified and results share nothing with them
# (or that an object is immutable), the type or precision of a result, or that the code copes with
# large or deeply nested input within the time limit and without hitting the recursion limit.
RULE_KINDS = (
    "example",
    "main behaviour",
    "edge case",
    "invalid input",
    "no mutation",
    "types and precision",
    "scale",
)


@dataclass(frozen=True)
class Task:
    """One benchmark task: its metadata, prompt, reference solution and tests."""

    id: str
    title: str
    category: str
    difficulty: str
    entry_points: tuple[str, ...]
    timeout_s: float
    prompt: str
    reference: str
    test_public: str
    test_hidden: str
    given: str | None = None
    test_rules: tuple[tuple[str, str], ...] = ()  # (hidden test function, rule kind)


def load_task(path: Path) -> Task:
    """Load one task from its directory `path` (tasks/<id>/)."""
    meta = json.loads((path / "task.json").read_text())
    given = (path / "given.py").read_text() if (path / "given.py").exists() else None
    prompt = (path / "prompt.md").read_text()
    if "{{given}}" in prompt:
        if given is None:
            raise ValueError(f"{path.name}: prompt uses {{{{given}}}} but there is no given.py")
        prompt = prompt.replace("{{given}}", given.rstrip("\n"))
    task = Task(
        id=meta["id"],
        title=meta["title"],
        category=meta["category"],
        difficulty=meta["difficulty"],
        entry_points=tuple(meta["entry_points"]),
        timeout_s=float(meta.get("timeout_s", 10)),
        prompt=prompt.strip() + "\n",
        reference=(path / "reference.py").read_text(),
        test_public=(path / "test_public.py").read_text(),
        test_hidden=(path / "test_hidden.py").read_text(),
        given=given,
        test_rules=tuple(meta.get("test_rules", {}).items()),
    )
    if task.id != path.name:
        raise ValueError(f"task id {task.id!r} does not match directory {path.name!r}")
    if task.category not in CATEGORIES or task.difficulty not in DIFFICULTIES:
        raise ValueError(f"{task.id}: unknown category or difficulty")
    if any(kind not in RULE_KINDS for _, kind in task.test_rules):
        raise ValueError(f"{task.id}: unknown rule kind in test_rules")
    return task


def load_tasks(tasks_dir: Path = TASKS_DIR) -> list[Task]:
    """Load every task under `tasks_dir`, sorted by id."""
    return [load_task(p) for p in sorted(tasks_dir.iterdir()) if (p / "task.json").exists()]


def stub_for(reference: str) -> str:
    """A trivial stub with the reference's interface: every function and method returns None.
    A task whose hidden tests this stub passes would not measure anything."""
    tree = ast.parse(reference)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.body = [ast.Return(value=ast.Constant(value=None))]
    return ast.unparse(tree) + "\n"


_ALWAYS_EQUAL = """
class _AlwaysEqual:
    def __eq__(self, other):
        return True

    def __ne__(self, other):
        return False

    def __hash__(self):
        return 0
"""

_EVERYTHING = """
class _Everything(
    ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError, RuntimeError
):
    pass
"""


def _stub_with(reference: str, header: str, body: str, init_body: str) -> str:
    tree = ast.parse(reference)
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            node.body = ast.parse(init_body if node.name == "__init__" else body).body
    return header.lstrip() + "\n\n" + ast.unparse(tree) + "\n"


def always_equal_stub(reference: str) -> str:
    """The reference's interface with no task logic: every function and method returns an object
    that compares equal to anything, so it passes any test that only checks `result == expected`.
    Constructors do nothing."""
    return _stub_with(reference, _ALWAYS_EQUAL, "return _AlwaysEqual()", "pass")


def raise_everything_stub(reference: str) -> str:
    """The reference's interface with no task logic: every function, method and constructor raises
    one exception that is a ValueError, TypeError, KeyError, IndexError, AttributeError,
    ZeroDivisionError and RuntimeError at once, so it passes every test that only checks that the
    right exception is raised."""
    return _stub_with(reference, _EVERYTHING, "raise _Everything()", "raise _Everything()")


ADVERSARIAL_STUBS = {
    "none": stub_for,
    "always equal": always_equal_stub,
    "raise everything": raise_everything_stub,
}
