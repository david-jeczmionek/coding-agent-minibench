"""Checks every task before any model is scored: python -m minibench.validate

For each task:
  - the reference solution passes all public and all hidden tests;
  - three stubs with the reference's interface and no task logic fail the hidden tests: every
    function returns None; every function returns an object that compares equal to anything;
    every function and constructor raises one exception that is a ValueError, TypeError,
    KeyError, IndexError, AttributeError, ZeroDivisionError and RuntimeError at once. The last
    two pass at most STUB_MAX_SHARE of a task's hidden tests (the hidden tests check types and
    reject such an exception), so neither can collect partial credit;
  - for fix-the-bug and refactor tasks, the given code fails the hidden tests (otherwise there is
    nothing to fix);
  - the public tests are a subset of the hidden tests (same test function names), so passing the
    hidden tests implies passing the examples the model was shown;
  - every `>>>` example in the prompt gives the shown output when run against the reference
    (doctest), so the prompt and the tests cannot drift apart when a prompt is edited.

Writes results/validation.json with the number of hidden test cases per task, which the runner
uses to detect a solution that exits early with a clean exit code.
"""

from __future__ import annotations

import ast
import doctest
import io
import json
import sys
import threading
from concurrent.futures import ThreadPoolExecutor

from . import sandbox
from .extract import fenced_blocks
from .tasks import ADVERSARIAL_STUBS, ROOT, Task, load_tasks

# The always-equal and raise-everything stubs may pass at most this share of a task's hidden
# tests. The None stub only has to fail the task: "a malformed line gives None" is a fair test
# that it passes (13 of the 20 hidden tests of m03_log_summary). minibench.analyze reports the
# share of hidden tests passed above each task's stub baseline next to the raw share.
STUB_MAX_SHARE = 0.2


def _test_names(source: str) -> set[str]:
    return {
        n.name
        for n in ast.parse(source).body
        if isinstance(n, ast.FunctionDef) and n.name.startswith("test")
    }


# doctest replaces the process-wide sys.stdout (and sys.displayhook) while it runs examples, and
# the tasks are validated in a thread pool: two runs at once would capture each other's output.
_DOCTEST_LOCK = threading.Lock()


def prompt_examples(task: Task) -> tuple[int, str]:
    """Runs the prompt's >>> examples against the reference (trusted code, run in-process, one
    task at a time). Returns (number of examples, doctest's report of the failures)."""
    given = (task.given or "").strip()
    text = "\n\n".join(
        b.body for b in fenced_blocks(task.prompt) if ">>>" in b.body and b.body.strip() != given
    )
    namespace: dict = {}
    exec(compile(task.reference, f"{task.id}/reference.py", "exec"), namespace)
    test = doctest.DocTestParser().get_doctest(text, namespace, task.id, None, 0)
    out = io.StringIO()
    with _DOCTEST_LOCK:
        result = doctest.DocTestRunner(optionflags=doctest.NORMALIZE_WHITESPACE).run(
            test, out=out.write
        )
    return result.attempted, out.getvalue() if result.failed else ""


def validate_task(task: Task) -> dict:
    """Check one task: reference passes, stub and given code fail, prompt examples hold."""
    ref_hidden = sandbox.run_tests(
        task.reference, task.test_hidden, task.entry_points, task.timeout_s
    )
    ref_public = sandbox.run_tests(
        task.reference, task.test_public, task.entry_points, task.timeout_s
    )
    stubs = {
        kind: sandbox.run_tests(
            make(task.reference), task.test_hidden, task.entry_points, task.timeout_s
        )
        for kind, make in ADVERSARIAL_STUBS.items()
    }
    given = (
        sandbox.run_tests(task.given, task.test_hidden, task.entry_points, task.timeout_s)
        if task.given
        else None
    )
    problems = []
    if not ref_hidden.passed:
        problems.append(
            f"reference fails hidden tests: {ref_hidden.status} "
            f"{ref_hidden.failed_tests[:2]} {ref_hidden.detail[:200]}"
        )
    if not ref_public.passed:
        problems.append(
            f"reference fails public tests: {ref_public.status} {ref_public.failed_tests[:2]}"
        )
    n_hidden = max(ref_hidden.n_passed, 1)
    for kind, stub in stubs.items():
        if stub.passed:
            problems.append(f"{kind} stub passes the hidden tests")
        elif kind != "none" and stub.n_passed > STUB_MAX_SHARE * n_hidden:
            problems.append(f"{kind} stub passes {stub.n_passed} of {n_hidden} hidden tests")
    if given is not None and given.passed:
        problems.append("given code already passes the hidden tests")
    if not _test_names(task.test_public) <= _test_names(task.test_hidden):
        problems.append("public tests are not all part of the hidden tests")
    n_examples, doctest_failures = prompt_examples(task)
    if not n_examples or doctest_failures:
        problems.append(
            f"prompt examples do not match the reference ({n_examples} examples): "
            f"{doctest_failures[:300]}"
        )
    return {
        "id": task.id,
        "ok": not problems,
        "problems": problems,
        "hidden_tests": ref_hidden.n_passed,
        "public_tests": ref_public.n_passed,
        "stubs": {
            kind: {"status": stub.status, "tests_passed": stub.n_passed}
            for kind, stub in stubs.items()
        },
        "given_status": given.status if given else None,
        "prompt_examples": n_examples,
        "reference_seconds": ref_hidden.seconds,
    }


def main() -> int:
    """Command-line entry point: validate all tasks, write validation.json; return exit code."""
    tasks = load_tasks()
    with ThreadPoolExecutor(max_workers=3) as pool:
        rows = list(pool.map(validate_task, tasks))
    for r in rows:
        mark = "ok  " if r["ok"] else "FAIL"
        print(
            f"{mark} {r['id']:28s} hidden {r['hidden_tests']:3d}  public {r['public_tests']}  "
            "stubs pass "
            + "/".join(f"{s['tests_passed']:2d}" for s in r["stubs"].values())
            + f"  given: {r['given_status'] or '-':15s} "
            f"{r['reference_seconds']:5.2f} s"
        )
        for p in r["problems"]:
            print(f"     {p}")
    out = ROOT / "results" / "validation.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    stub_share = {
        kind: round(
            100
            * sum(r["stubs"][kind]["tests_passed"] / r["hidden_tests"] for r in rows)
            / len(rows),
            1,
        )
        for kind in ADVERSARIAL_STUBS
    }
    print(
        "stubs ("
        + ", ".join(ADVERSARIAL_STUBS)
        + "): tasks solved "
        + "/".join(
            str(sum(r["stubs"][k]["status"] == "passed" for r in rows)) for k in ADVERSARIAL_STUBS
        )
        + ", mean share of hidden tests passed "
        + "/".join(f"{v}%" for v in stub_share.values())
    )
    out.write_text(
        json.dumps(
            {
                "isolation": sandbox.isolation_mode(),
                "stub_max_share": STUB_MAX_SHARE,
                "stub_mean_share_pct": stub_share,
                "tasks": rows,
            },
            indent=1,
        )
        + "\n"
    )
    bad = [r["id"] for r in rows if not r["ok"]]
    print(f"{len(rows) - len(bad)}/{len(rows)} tasks valid" + (f"; failing: {bad}" if bad else ""))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
