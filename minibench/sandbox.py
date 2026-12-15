"""Runs untrusted model code against pytest tests in a separate, restricted process.

Each run gets a fresh temporary directory holding solution.py (the model's code), the test file
and a conftest.py that records per-test outcomes as JSON. The process is started with:

- python -I -B (isolated mode: no PYTHON* environment variables, no user site-packages, no
  bytecode files) and a minimal environment;
- resource limits (CPU seconds, file size, open files, no core dumps; address space on Linux);
- a time limit for the whole test file, enforced inside the process with SIGALRM so that the
  tests that passed before a slow test still count, and a wall-clock kill of the whole process
  group a few seconds later as a backstop;
- only the standard library importable (an import hook blocks everything else);
- no network: on macOS through sandbox-exec, which also limits file writes to the run's own
  directory; on Linux through an unprivileged network namespace (unshare -rn) when the kernel
  allows it. In every case socket connections are additionally blocked inside Python.

This keeps a buggy or careless solution (infinite loop, huge output, stray network call, file
writes) from affecting the machine or the benchmark. It is not a security boundary against code
written to escape it; for that, run the harness inside a container with --network none.
"""

from __future__ import annotations

import ast
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass, field
from functools import lru_cache
from pathlib import Path

MEMORY_LIMIT_BYTES = 2 * 1024**3
# The test file's time limit is enforced inside the process (see CONFTEST); the parent kills the
# process group only this many seconds later, for code that never returns to the interpreter.
KILL_GRACE_S = 3.0
FILE_SIZE_LIMIT_BYTES = 50 * 1024**2
OUTPUT_LIMIT_CHARS = 4000

CONFTEST = r'''
import importlib.abc
import json
import os
import signal
import socket
import sys
import time

import pytest

# Tasks allow the standard library only. Block anything else, so a solution that imports numpy
# fails the same way on every machine, whatever happens to be installed next to pytest.
_ALLOWED = set(sys.stdlib_module_names) | {
    "pytest",
    "_pytest",
    "pluggy",
    "iniconfig",
    "packaging",
    "py",
    "solution",
    "test_task",
    "conftest",
}


class _StdlibOnly(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        if fullname.split(".")[0] not in _ALLOWED:
            raise ModuleNotFoundError(
                f"No module named {fullname!r} (only the standard library is available)"
            )
        return None


sys.meta_path.insert(0, _StdlibOnly())


def _no_network(*args, **kwargs):
    raise OSError("network access is disabled in the test sandbox")


socket.socket.connect = _no_network
socket.socket.connect_ex = _no_network
socket.create_connection = _no_network
socket.getaddrinfo = _no_network

# Time limit for the whole test file, enforced inside the process so that the tests that finished
# before a slow one still count. The parent passes the deadline (epoch seconds) and kills the
# process a little later as a backstop (code stuck inside a C call never sees the signal).
_DEADLINE = float(os.environ.get("MINIBENCH_DEADLINE", "inf"))
_STATE = {"armed": False, "expired": False}


class TestTimeout(BaseException):
    """BaseException, so that a solution's `except Exception:` cannot swallow it."""


def _on_alarm(signum, frame):
    _STATE["expired"] = True
    if _STATE["armed"]:
        raise TestTimeout("time limit for the test file reached")


if _DEADLINE != float("inf"):
    signal.signal(signal.SIGALRM, _on_alarm)
    signal.setitimer(signal.ITIMER_REAL, max(_DEADLINE - time.time(), 0.001))


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    _STATE["armed"] = True  # importing the solution happens during collection
    try:
        return (yield)
    finally:
        _STATE["armed"] = False


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    if _STATE["expired"] or time.time() >= _DEADLINE:
        _STATE["expired"] = True
        raise TestTimeout("time limit for the test file reached before this test started")
    _STATE["armed"] = True
    try:
        return (yield)
    finally:
        _STATE["armed"] = False


_TESTS, _COLLECT = [], []


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    rep = outcome.get_result()
    if rep.when == "call" or rep.failed:
        entry = {"test": item.name, "when": rep.when, "outcome": rep.outcome}
        if rep.failed and call.excinfo is not None:
            entry["exc_type"] = call.excinfo.typename
            entry["message"] = str(call.excinfo.value)[:400]
        _TESTS.append(entry)


def pytest_collectreport(report):
    if report.failed:
        _COLLECT.append(str(report.longrepr)[-2000:])


def pytest_sessionfinish(session, exitstatus):
    signal.setitimer(signal.ITIMER_REAL, 0)
    with open("_report.json", "w") as f:
        json.dump({"exitstatus": int(exitstatus), "tests": _TESTS, "collect_errors": _COLLECT}, f)
'''

SANDBOX_PROFILE = """(version 1)
(allow default)
(deny network*)
(deny file-write*)
(allow file-write* (subpath "{workdir}") (literal "/dev/null") (literal "/dev/tty") (regex #"^/dev/fd/"))
"""  # noqa: E501


@dataclass
class TestResult:
    """Outcome of one test run. status is "passed" or the reason for failing (see classify)."""

    status: str
    passed: bool = False
    n_passed: int = 0
    n_failed: int = 0
    failed_tests: list = field(default_factory=list)
    detail: str = ""
    seconds: float = 0.0
    isolation: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def defined_names(code: str) -> set[str]:
    """Names bound at module level (functions, classes, assignments, imports), including inside
    module-level if/try blocks. Used to report a missing function before running anything."""
    names: set[str] = set()

    def visit(body) -> None:
        for node in body:
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
                names.add(node.name)
            elif isinstance(node, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
                targets = node.targets if isinstance(node, ast.Assign) else [node.target]
                for t in targets:
                    names.update(n.id for n in ast.walk(t) if isinstance(n, ast.Name))
            elif isinstance(node, (ast.Import, ast.ImportFrom)):
                names.update((a.asname or a.name).split(".")[0] for a in node.names)
            elif isinstance(node, (ast.If, ast.Try, ast.With)):
                for part in ("body", "orelse", "finalbody"):
                    visit(getattr(node, part, []))
                for handler in getattr(node, "handlers", []):
                    visit(handler.body)

    visit(ast.parse(code).body)
    return names


@lru_cache(maxsize=1)
def isolation_mode() -> str:
    """The strongest network isolation available on this machine."""
    if sys.platform == "darwin" and shutil.which("sandbox-exec"):
        return "sandbox-exec"
    if sys.platform.startswith("linux") and shutil.which("unshare"):
        try:
            ok = (
                subprocess.run(
                    ["unshare", "-rn", "true"], capture_output=True, timeout=5
                ).returncode
                == 0
            )
        except (OSError, subprocess.SubprocessError):
            ok = False
        if ok:
            return "unshare-net"
    return "python-guard"


def _limits(cpu_seconds: int):
    def apply() -> None:
        import resource

        resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 1))
        resource.setrlimit(resource.RLIMIT_FSIZE, (FILE_SIZE_LIMIT_BYTES, FILE_SIZE_LIMIT_BYTES))
        resource.setrlimit(resource.RLIMIT_CORE, (0, 0))
        resource.setrlimit(resource.RLIMIT_NOFILE, (256, 256))
        if sys.platform.startswith("linux"):  # macOS does not enforce RLIMIT_AS
            resource.setrlimit(resource.RLIMIT_AS, (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES))

    return apply


def _last_error_line(text: str) -> str:
    lines = [
        ln.strip()[1:].strip()
        for ln in text.splitlines()
        if re.match(r"^E\s+\w*(Error|Exception)", ln)
    ]
    return lines[-1] if lines else text.strip().splitlines()[-1] if text.strip() else ""


def classify(
    report: dict | None, returncode: int | None, timed_out: bool, expected_tests: int | None
) -> tuple[str, str]:
    """Maps a pytest run to one failure reason (or "passed").

    syntax error / missing name are decided before running (see run_tests). Here:
      timeout            the file's time limit was reached (in a test, while importing the
                         solution, or the process had to be killed)
      import error       importing the solution failed with ImportError/ModuleNotFoundError
      error at import    any other exception while importing the solution
      wrong answer       a test assertion failed
      no error raised    the test expected an exception (pytest.raises) and none came
      exception          the solution raised an exception inside a test (type in detail)
      crash              the process died or exited without a complete report
    """
    if timed_out or returncode in (-signal.SIGXCPU, -signal.SIGKILL):
        return "timeout", ""
    if report is None:
        return "crash", f"exit code {returncode}"
    if report["collect_errors"]:
        if "TestTimeout" in report["collect_errors"][0]:
            return "timeout", "while importing the solution"
        err = _last_error_line(report["collect_errors"][0])
        if re.match(r"(ModuleNotFoundError|ImportError)\b", err):
            return "import error", err
        return "error at import", err
    failed = [t for t in report["tests"] if t["outcome"] == "failed"]
    if failed:
        first = failed[0]
        exc = first.get("exc_type", "")
        msg = first.get("message", "")
        if exc == "TestTimeout":
            return "timeout", first["test"]
        if exc == "AssertionError":
            return "wrong answer", first["test"]
        if exc == "Failed" and "DID NOT RAISE" in msg:
            return "no error raised", first["test"]
        return "exception", f"{exc} in {first['test']}"
    n_passed = sum(t["outcome"] == "passed" for t in report["tests"])
    if returncode != 0 or (expected_tests is not None and n_passed != expected_tests):
        return "crash", f"exit code {returncode}, {n_passed} tests passed"
    return "passed", ""


def run_tests(
    code: str,
    test_source: str,
    entry_points: list[str] = (),
    timeout_s: float = 10.0,
    expected_tests: int | None = None,
    isolation: str | None = None,
) -> TestResult:
    """Runs test_source (a pytest module that imports from `solution`) against code."""
    if not code.strip():
        return TestResult(status="no code")
    try:
        compile(code, "solution.py", "exec")
    except (SyntaxError, ValueError) as e:
        return TestResult(status="syntax error", detail=f"{type(e).__name__}: {e}")
    missing = [n for n in entry_points if n not in defined_names(code)]
    if missing:
        return TestResult(status="missing name", detail=", ".join(missing))

    mode = isolation or isolation_mode()
    workdir = Path(tempfile.mkdtemp(prefix="minibench-")).resolve()
    try:
        (workdir / "solution.py").write_text(code)
        (workdir / "test_task.py").write_text(test_source)
        (workdir / "conftest.py").write_text(CONFTEST)
        cmd = [
            sys.executable,
            "-I",
            "-B",
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            "--no-header",
            "-o",
            "console_output_style=classic",
            "test_task.py",
        ]
        if mode == "sandbox-exec":
            profile = workdir / "_sandbox.sb"
            profile.write_text(SANDBOX_PROFILE.format(workdir=workdir))
            cmd = ["sandbox-exec", "-f", str(profile)] + cmd
        elif mode == "unshare-net":
            cmd = ["unshare", "-rn"] + cmd
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(workdir),
            "LANG": "C.UTF-8",
            "TMPDIR": str(workdir),
            "MINIBENCH_DEADLINE": repr(time.time() + timeout_s),
        }
        started = time.monotonic()
        proc = subprocess.Popen(
            cmd,
            cwd=workdir,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            start_new_session=True,
            preexec_fn=_limits(int(timeout_s + KILL_GRACE_S) + 1),
        )
        timed_out = False
        try:
            out, _ = proc.communicate(timeout=timeout_s + KILL_GRACE_S)
        except subprocess.TimeoutExpired:
            timed_out = True
            os.killpg(proc.pid, signal.SIGKILL)
            out, _ = proc.communicate()
        seconds = time.monotonic() - started
        report_path = workdir / "_report.json"
        report = (
            json.loads(report_path.read_text()) if report_path.exists() and not timed_out else None
        )
        status, detail = classify(report, proc.returncode, timed_out, expected_tests)
        tests = report["tests"] if report else []
        failed = [
            {k: t.get(k, "") for k in ("test", "exc_type", "message")}
            for t in tests
            if t["outcome"] == "failed"
        ]
        if status in ("crash", "error at import", "import error") and not detail:
            detail = out.decode(errors="replace")[-OUTPUT_LIMIT_CHARS:]
        return TestResult(
            status=status,
            passed=status == "passed",
            n_passed=sum(t["outcome"] == "passed" for t in tests),
            n_failed=len(failed),
            failed_tests=failed,
            detail=detail[:OUTPUT_LIMIT_CHARS],
            seconds=round(seconds, 2),
            isolation=mode,
        )
    finally:
        shutil.rmtree(workdir, ignore_errors=True)
