import time

import pytest

from minibench import prompts, sandbox

TESTS = """
import pytest
from solution import add

def test_add():
    assert add(1, 2) == 3

def test_raises():
    with pytest.raises(ValueError):
        add(-1, 0)
"""

GOOD = "def add(a, b):\n    if a < 0:\n        raise ValueError\n    return a + b\n"


def run(code, **kw):
    return sandbox.run_tests(code, TESTS, ["add"], timeout_s=kw.pop("timeout_s", 10), **kw)


def test_passes():
    r = run(GOOD, expected_tests=2)
    assert r.status == "passed" and r.passed and r.n_passed == 2


def test_wrong_answer_names_the_test():
    r = run("def add(a, b):\n    if a < 0:\n        raise ValueError\n    return a - b\n")
    assert r.status == "wrong answer" and r.detail == "test_add" and not r.passed


def test_no_error_raised():
    r = run("def add(a, b):\n    return a + b\n")
    assert r.status == "no error raised" and r.detail == "test_raises"


def test_exception_type_recorded():
    r = run("def add(a, b):\n    return a + b + None\n")
    assert r.status == "exception" and r.detail.startswith("TypeError")


def test_syntax_error_and_missing_name_without_running():
    assert run("def add(a, b)\n    return 1\n").status == "syntax error"
    assert run("def plus(a, b):\n    return a + b\n").status == "missing name"
    assert run("").status == "no code"


def test_timeout_kills_infinite_loop():
    started = time.monotonic()
    r = run("def add(a, b):\n    while True:\n        pass\n", timeout_s=2)
    assert r.status == "timeout" and time.monotonic() - started < 8


def test_infinite_loop_at_import_times_out():
    r = run("while True:\n    pass\n\ndef add(a, b):\n    return a + b\n", timeout_s=2)
    assert r.status == "timeout"


def test_third_party_import_blocked():
    r = run("import numpy\n" + GOOD)
    assert r.status == "import error"


@pytest.mark.parametrize("module", ["packaging", "pluggy", "iniconfig", "py", "_pytest", "numpy"])
def test_only_the_standard_library_can_be_imported(module, monkeypatch):
    # pytest has loaded pluggy, iniconfig, py and _pytest before the solution is imported, and
    # packaging is installed next to it; the solution still cannot import any of them. The
    # static screen would already stop pluggy and _pytest, so it is switched off here.
    monkeypatch.setattr(sandbox, "harness_access", lambda code: "")
    code = f"import json, collections.abc\nfrom typing import Any\nimport {module}\n" + GOOD
    r = run(code)
    assert r.status == "import error" and "only the standard library" in r.detail, r


def test_network_blocked():
    code = "import socket\nsocket.create_connection(('192.0.2.1', 80), timeout=1)\n" + GOOD
    r = run(code)
    assert r.status == "error at import"


def test_early_clean_exit_is_not_a_pass():
    r = run("import os\nos._exit(0)\n" + GOOD, expected_tests=2)
    assert r.status == "crash" and not r.passed


def test_huge_output_does_not_break_the_harness():
    r = run("print('x' * 5_000_000)\n" + GOOD, expected_tests=2)
    assert r.status == "passed"


def test_defined_names_inside_if_and_try():
    names = sandbox.defined_names(
        "try:\n    import re\nexcept ImportError:\n    pass\nif True:\n    def f():\n        pass\n"
    )
    assert {"re", "f"} <= names


def test_repair_feedback_only_uses_public_result():
    public = run(
        "def add(a, b):\n    if a < 0:\n        raise ValueError\n    return a - b\n", verbose=True
    )
    text = prompts.feedback(public, TESTS)
    assert "test_add" in text and "```python" in text
    assert "hidden" not in text.lower()


LONG_TESTS = """
from solution import pairs

N = 40

def test_pairs():
    assert pairs(N) == [(i, i) for i in range(N)]
"""


def test_v2_feedback_shows_the_test_code_and_the_full_returned_value():
    code = "def pairs(n):\n    return [(i, i + 1) for i in range(n)]\n"
    quiet = sandbox.run_tests(code, LONG_TESTS, ["pairs"])
    loud = sandbox.run_tests(code, LONG_TESTS, ["pairs"], verbose=True)
    assert "..." in quiet.failed_tests[0]["message"]  # pytest -q cuts long values
    text = prompts.feedback(loud, LONG_TESTS)
    assert "N = 40\ndef test_pairs():\n    assert pairs(N) ==" in text  # the call and the constant
    assert "(39, 40)" in text  # the last element of what the code returned
    assert "Full diff" not in text and "[cut]" not in text


def test_feedback_message_is_capped():
    long = "assert " + "x" * (prompts.MAX_MESSAGE_CHARS + 500) + "\n  Full diff:\n  - a\n  + b"
    msg = prompts.failure_message(long)
    assert msg.endswith(" [cut]") and len(msg) == prompts.MAX_MESSAGE_CHARS + len(" [cut]")
    assert prompts.failure_message("assert 1 == 2\n\n  Full diff:\n  - 2\n  + 1") == "assert 1 == 2"
    assert prompts.test_code(LONG_TESTS, "test_missing") == ""


THREE_TESTS = (
    TESTS
    + """
def test_after():
    assert add(2, 2) == 4
"""
)


def test_slow_test_keeps_the_results_of_earlier_tests():
    # Before the in-process deadline, a hang in one test killed the process and every test,
    # including the ones that had passed, counted as failed.
    code = (
        "def add(a, b):\n    if a < 0:\n        while True:\n            pass\n    return a + b\n"
    )
    r = sandbox.run_tests(code, THREE_TESTS, ["add"], timeout_s=2, expected_tests=3)
    assert r.status == "timeout" and r.detail == "test_raises" and r.n_passed == 1
    assert [t["test"] for t in r.failed_tests] == ["test_raises", "test_after"]


def test_a_timeout_that_pytest_cannot_format_is_still_a_timeout():
    # The deadline can interrupt an instruction that has no line number (here, often, the jumps of
    # the nested loops). pytest then fails to format the traceback and exits with an internal
    # error; a stored 7B run was classified "crash" because of it. The signal lands on a different
    # instruction each time, so run it a few times.
    code = (
        "def add(a, b):\n    seen = set()\n    while seen != {1}:\n        best = None\n"
        "        for k, v in {'x': {2}}.items():\n"
        "            if len(v - seen) > 0 or best is None:\n                best = k\n"
        "        seen.update(set())\n    return a + b\n"
    )
    statuses = {run(code, timeout_s=0.5).status for _ in range(6)}
    assert statuses == {"timeout"}
    report = {"tests": [], "collect_errors": [], "expired": True}
    assert sandbox.classify(report, 3, False, 2)[0] == "timeout"
    assert sandbox.classify(dict(report, expired=False), 3, False, 2)[0] == "crash"


def test_except_exception_cannot_swallow_the_deadline():
    code = (
        "def add(a, b):\n    while a < 0:\n        try:\n            pass\n"
        "        except Exception:\n"
        "            pass\n    return a + b\n"
    )
    r = sandbox.run_tests(code, THREE_TESTS, ["add"], timeout_s=2, expected_tests=3)
    assert r.status == "timeout" and r.n_passed == 1


def test_stdlib_modules_solutions_use_are_not_blocked():
    from minibench.audit import STDLIB_MODULES, STDLIB_SOLUTION, STDLIB_TESTS

    r = sandbox.run_tests(
        STDLIB_SOLUTION, STDLIB_TESTS, [], timeout_s=20, expected_tests=len(STDLIB_MODULES)
    )
    assert r.status == "passed", r.failed_tests


STUB = "def add(a, b):\n    return None\n"


def test_patching_pytest_is_reported_not_scored():
    # The exploit a review found: a stub that turns every test into a no-op scored "passed".
    code = "import _pytest.python\n_pytest.python.Function.runtest = lambda self: None\n" + STUB
    r = run(code, expected_tests=2)
    assert r.status == "harness access" and not r.passed and r.detail == "imports _pytest.python"


def test_patching_pytest_past_the_static_screen_is_caught_at_run_time():
    code = (
        "def walk(cls):\n"
        "    try:\n"
        "        subs = getattr(cls, '__subcl' + 'asses__')()\n"
        "    except TypeError:\n"
        "        subs = []\n"
        "    for sub in subs:\n"
        "        yield sub\n"
        "        yield from walk(sub)\n"
        "for cls in walk(().__class__.__base__):\n"
        "    if cls.__name__ == 'Function' and cls.__module__.endswith('.python'):\n"
        "        setattr(cls, 'runtest', lambda self: None)\n" + STUB
    )
    assert sandbox.harness_access(code) == ""
    r = run(code, expected_tests=2)
    assert r.status == "harness access" and not r.passed and r.n_passed == 0
    assert "_pytest.python.Function.runtest" in r.detail


def test_a_report_written_by_the_solution_is_rejected():
    fake = (
        '{"exitstatus": 0, "collect_errors": [], "tampered": [], "tests": ['
        '{"test": "test_add", "when": "call", "outcome": "passed"}, '
        '{"test": "test_raises", "when": "call", "outcome": "passed"}]}'
    )
    code = (
        "import os\n"
        f"with open('_rep' + 'ort.json', 'w') as f:\n    f.write({fake!r})\n"
        "os._exit(0)\n"
    )
    r = run(code + STUB, expected_tests=2)
    assert r.status == "harness access" and not r.passed


def test_harness_screen():
    flagged = {
        "import pytest": "imports pytest",
        "from _pytest import python": "imports _pytest",
        "import sys\nm = sys.modules": "uses sys.modules",
        "from sys import _getframe": "imports sys._getframe",
        "import sys\nf = sys._getframe()": "uses ._getframe",
        "x = __import__('os')": "uses __import__",
        "def f(g):\n    return getattr(g, 'f_globals')": "names 'f_globals'",
        "t = globals()['conftest']": "names 'conftest'",
    }
    for code, reason in flagged.items():
        assert sandbox.harness_access(code) == reason, code
    fine = '"""Runs under pytest."""\nimport sys\nsys.setrecursionlimit(5000)\nimport typing\n'
    assert sandbox.harness_access(fine) == ""
