import time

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
    public = run("def add(a, b):\n    if a < 0:\n        raise ValueError\n    return a - b\n")
    text = prompts.feedback(public)
    assert "test_add" in text and "```python" in text
    assert "hidden" not in text.lower()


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
