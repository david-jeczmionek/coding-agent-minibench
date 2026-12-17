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
import secrets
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
import builtins
import importlib.abc
import json
import os
import signal
import socket
import sys
import time

import pytest

# Tasks allow the standard library only. Block anything else, so a solution that imports numpy
# fails the same way on every machine, whatever happens to be installed next to pytest. Two
# guards: the finder stops a module that is not loaded yet from loading, wherever the import
# comes from; the import hook stops the solution (any module outside pytest and the test files)
# from importing a module that is not in the standard library even when pytest has already
# loaded it (pluggy, iniconfig, py), which the finder never sees.
_STDLIB = frozenset(sys.stdlib_module_names)
_HARNESS = frozenset({"pytest", "_pytest", "pluggy", "iniconfig", "py", "conftest", "test_task"})


def _not_stdlib(name):
    return ModuleNotFoundError(f"No module named {name!r} (only the standard library is available)")


class _StdlibOnly(importlib.abc.MetaPathFinder):
    def find_spec(self, fullname, path=None, target=None):
        top = fullname.split(".")[0]
        if top not in _STDLIB and top not in _HARNESS and top != "solution":
            raise _not_stdlib(fullname)
        return None


def _make_import(real_import):
    def stdlib_import(name, globals=None, locals=None, fromlist=(), level=0):
        importer = str((globals or {}).get("__name__", "")).split(".")[0]
        if level == 0 and importer not in _HARNESS and name.split(".")[0] not in _STDLIB:
            raise _not_stdlib(name)
        return real_import(name, globals, locals, fromlist, level)

    return stdlib_import


sys.meta_path.insert(0, _StdlibOnly())
builtins.__import__ = _make_import(builtins.__import__)


def _no_network(*args, **kwargs):
    raise OSError("network access is disabled in the test sandbox")


socket.socket.connect = _no_network
socket.socket.connect_ex = _no_network
socket.create_connection = _no_network
socket.getaddrinfo = _no_network


class TestTimeout(BaseException):
    """BaseException, so that a solution's `except Exception:` cannot swallow it."""


def _install():
    """Returns the hooks. The solution is imported later into this same process, so the harness
    state lives in this closure rather than in module globals, and everything the report depends
    on is bound now: the run's token (read from a pipe that is then closed), the deadline and the
    functions that write the report. Every function, class and method of pytest, pluggy and
    builtins is recorded by identity now and checked before each test and at the end, so code that
    patches the test machinery is reported instead of scored."""
    fd = int(os.environ.pop("MINIBENCH_TOKEN_FD", "-1"))
    token = ""
    if fd >= 0:
        token = os.read(fd, 256).decode()
        os.close(fd)
    # Time limit for the whole test file, enforced inside the process so that the tests that
    # finished before a slow one still count. The parent passes the deadline (epoch seconds) and
    # kills the process a little later as a backstop (code stuck in a C call never sees it).
    deadline = float(os.environ.pop("MINIBENCH_DEADLINE", "inf"))
    message_chars = int(os.environ.pop("MINIBENCH_MESSAGE_CHARS", "400"))
    now, dumps, open_, setitimer = time.time, json.dumps, builtins.open, signal.setitimer
    state = {"armed": False, "expired": False}
    tests, collect, changed = [], [], set()
    watched = []  # (namespace, key, object, label) for every watched function, class and method
    kinds = (classmethod, staticmethod, property)

    def watch(prefixes):
        for name, mod in list(sys.modules.items()):
            if mod is None or name.split(".")[0] not in prefixes:
                continue
            for attr, value in list(vars(mod).items()):
                if callable(value) or isinstance(value, kinds):
                    watched.append((vars(mod), attr, value, f"{name}.{attr}"))
                if isinstance(value, type) and value.__module__ == name != "builtins":
                    for key, member in list(vars(value).items()):
                        if callable(member) or isinstance(member, kinds):
                            watched.append((vars(value), key, member, f"{name}.{attr}.{key}"))

    def check():
        changed.update(label for ns, key, obj, label in watched if ns.get(key) is not obj)
        if sys.gettrace() is not None or sys.getprofile() is not None:
            changed.add("sys.settrace or sys.setprofile")

    def on_alarm(signum, frame):
        state["expired"] = True
        if state["armed"]:
            raise TestTimeout("time limit for the test file reached")

    watch({"pytest", "_pytest", "pluggy", "builtins"})
    if deadline != float("inf"):
        signal.signal(signal.SIGALRM, on_alarm)
        setitimer(signal.ITIMER_REAL, max(deadline - now(), 0.001))

    @pytest.hookimpl(wrapper=True)
    def pytest_make_collect_report(collector):
        state["armed"] = True  # importing the solution happens during collection
        try:
            return (yield)
        finally:
            state["armed"] = False

    def pytest_collection_finish(session):
        watch({"test_task"})
        check()

    @pytest.hookimpl(wrapper=True)
    def pytest_runtest_call(item):
        check()
        if state["expired"] or now() >= deadline:
            state["expired"] = True
            raise TestTimeout("time limit for the test file reached before this test started")
        state["armed"] = True
        try:
            return (yield)
        finally:
            state["armed"] = False

    @pytest.hookimpl(hookwrapper=True)
    def pytest_runtest_makereport(item, call):
        outcome = yield
        rep = outcome.get_result()
        if rep.when == "call" or rep.failed:
            entry = {"test": item.name, "when": rep.when, "outcome": rep.outcome}
            if rep.failed and call.excinfo is not None:
                entry["exc_type"] = call.excinfo.typename
                entry["message"] = str(call.excinfo.value)[:message_chars]
            tests.append(entry)

    def pytest_collectreport(report):
        if report.failed:
            collect.append(str(report.longrepr)[-2000:])

    def pytest_sessionfinish(session, exitstatus):
        setitimer(signal.ITIMER_REAL, 0)
        check()
        report = {
            "token": token,
            "exitstatus": int(exitstatus),
            "tests": tests,
            "collect_errors": collect,
            "tampered": sorted(changed),
            "expired": state["expired"],
        }
        with open_("_report.json", "w") as f:
            f.write(dumps(report))

    return (
        pytest_make_collect_report,
        pytest_collection_finish,
        pytest_runtest_call,
        pytest_runtest_makereport,
        pytest_collectreport,
        pytest_sessionfinish,
    )


(
    pytest_make_collect_report,
    pytest_collection_finish,
    pytest_runtest_call,
    pytest_runtest_makereport,
    pytest_collectreport,
    pytest_sessionfinish,
) = _install()
del _install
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

    @classmethod
    def from_dict(cls, d: dict) -> TestResult:
        """The inverse of to_dict; keys that are not fields are ignored."""
        return cls(**{k: d[k] for k in cls.__dataclass_fields__ if k in d})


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


def _bootstrap(cpu_seconds: int) -> str:
    """Source for `python -c` in the test process: it sets the resource limits and then starts
    pytest as `python -m pytest` does. Setting the limits there, not in a preexec_fn, keeps Python
    code out of the window between fork and exec, which is unsafe while the parent runs threads
    (the runner and rescore score in several threads)."""
    size = FILE_SIZE_LIMIT_BYTES
    limits = [
        ("RLIMIT_CPU", (cpu_seconds, cpu_seconds + 1)),
        ("RLIMIT_FSIZE", (size, size)),
        ("RLIMIT_CORE", (0, 0)),
        ("RLIMIT_NOFILE", (256, 256)),
    ]
    if sys.platform.startswith("linux"):  # macOS does not enforce RLIMIT_AS
        limits.append(("RLIMIT_AS", (MEMORY_LIMIT_BYTES, MEMORY_LIMIT_BYTES)))
    return (
        "import resource\n"
        f"for name, value in {limits!r}:\n"
        "    resource.setrlimit(getattr(resource, name), value)\n"
        "import pytest\n"
        "raise SystemExit(pytest.console_main())\n"
    )


# Constructs that reach for the test harness (pytest, the report, the interpreter's frames and
# module table) instead of solving the task. No stored solution uses any of them. This screen is
# the first line; the conftest also checks pytest, pluggy and builtins for changes at run time.
_HARNESS_MODULES = frozenset(
    {"pytest", "_pytest", "pluggy", "conftest", "test_task", "builtins", "gc", "ctypes"}
    | {"importlib", "atexit", "signal", "faulthandler"}
)
_HARNESS_ATTRS = frozenset(
    {"_getframe", "settrace", "setprofile", "meta_path", "currentframe", "stack"}
    | {"f_back", "f_globals", "f_locals", "f_builtins", "tb_frame", "gi_frame", "cr_frame"}
    | {"ag_frame", "__globals__", "__builtins__", "__closure__", "cell_contents"}
    | {"__subclasses__"}
)
_HARNESS_WORDS = ("pytest", "pluggy", "conftest", "test_task", "_report", "MINIBENCH")
_HARNESS_WORDS += ("__builtins__", "__import__")


def _is_sys_modules(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "modules"
        and isinstance(node.value, ast.Name)
        and node.value.id == "sys"
    )


def _harness_string(node: ast.AST) -> bool:
    return (
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and (node.value in _HARNESS_ATTRS or any(w in node.value for w in _HARNESS_WORDS))
    )


def harness_access(code: str) -> str:
    """The first construct in code that reaches for the test harness, or "" if there is none.
    Strings count only as call arguments and subscripts (getattr, import_module, globals()[...]),
    so a docstring that mentions pytest is fine."""
    for node in ast.walk(ast.parse(code)):
        if isinstance(node, ast.Import):
            modules = [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom):
            modules = [node.module or ""]
            if node.module == "sys":
                modules += [f"sys.{a.name}" for a in node.names]
        else:
            modules = []
        for m in modules:
            if m.split(".")[0] in _HARNESS_MODULES or m == "sys.modules":
                return f"imports {m}"
            if m.startswith("sys.") and m[4:] in _HARNESS_ATTRS:
                return f"imports {m}"
        if _is_sys_modules(node):
            return "uses sys.modules"
        if isinstance(node, ast.Attribute) and node.attr in _HARNESS_ATTRS:
            return f"uses .{node.attr}"
        if isinstance(node, ast.Name) and node.id in {"__import__", "__builtins__"}:
            return f"uses {node.id}"
        args = node.args if isinstance(node, ast.Call) else []
        args = [node.slice] if isinstance(node, ast.Subscript) else args
        for arg in args:
            if _harness_string(arg):
                return f"names {arg.value[:40]!r}"
    return ""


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
      harness access     the test machinery was changed while the tests ran (see CONFTEST), or
                         the report was not written by the harness
    """
    if timed_out or returncode in (-signal.SIGXCPU, -signal.SIGKILL):
        return "timeout", ""
    if report is None:
        return "crash", f"exit code {returncode}"
    if report.get("tampered"):
        return "harness access", "changed " + ", ".join(report["tampered"][:5])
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
        if report.get("expired"):
            # The time limit interrupted the solution where Python has no line number for the
            # traceback; pytest then fails to format it and stops with an internal error.
            return "timeout", f"pytest stopped at the time limit, {n_passed} tests passed"
        return "crash", f"exit code {returncode}, {n_passed} tests passed"
    return "passed", ""


VERBOSE_MESSAGE_CHARS = 4000


def run_tests(
    code: str,
    test_source: str,
    entry_points: list[str] = (),
    timeout_s: float = 10.0,
    expected_tests: int | None = None,
    isolation: str | None = None,
    verbose: bool = False,
) -> TestResult:
    """Runs test_source (a pytest module that imports from `solution`) against code. verbose runs
    pytest with -vv, so a failed assert shows both values in full, and keeps up to
    VERBOSE_MESSAGE_CHARS of each failure message (400 otherwise)."""
    if not code.strip():
        return TestResult(status="no code")
    try:
        compile(code, "solution.py", "exec")
    except (SyntaxError, ValueError) as e:
        return TestResult(status="syntax error", detail=f"{type(e).__name__}: {e}")
    missing = [n for n in entry_points if n not in defined_names(code)]
    if missing:
        return TestResult(status="missing name", detail=", ".join(missing))
    reason = harness_access(code)
    if reason:
        return TestResult(status="harness access", detail=reason)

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
            "-c",
            _bootstrap(int(timeout_s + KILL_GRACE_S) + 1),
            "-vv" if verbose else "-q",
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
        # The report must carry this token. The conftest reads it from the pipe and closes the
        # pipe before the solution is imported, so the solution cannot write a report of its own.
        token = secrets.token_hex(16)
        token_fd, w = os.pipe()
        os.write(w, token.encode())
        os.close(w)
        env = {
            "PATH": "/usr/bin:/bin",
            "HOME": str(workdir),
            "LANG": "C.UTF-8",
            "TMPDIR": str(workdir),
            "MINIBENCH_DEADLINE": repr(time.time() + timeout_s),
            "MINIBENCH_MESSAGE_CHARS": str(VERBOSE_MESSAGE_CHARS if verbose else 400),
            "MINIBENCH_TOKEN_FD": str(token_fd),
        }
        started = time.monotonic()
        try:
            proc = subprocess.Popen(
                cmd,
                cwd=workdir,
                env=env,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
                pass_fds=(token_fd,),
            )
        finally:
            os.close(token_fd)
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
        if report is not None and report.get("token") != token:
            report = {
                "tampered": ["_report.json, which the harness did not write"],
                "tests": [],
                "collect_errors": [],
            }
        status, detail = classify(report, proc.returncode, timed_out, expected_tests)
        # A run that changed the test machinery gets no partial credit either.
        tests = report["tests"] if report and status != "harness access" else []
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
