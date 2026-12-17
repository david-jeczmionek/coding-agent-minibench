"""Prompts for the first attempt and for repair rounds.

Repair rounds only ever show the results of the PUBLIC tests, which are the examples already in
the task prompt. Hidden-test names, inputs and messages never reach the model.

FEEDBACK_VERSION names the repair feedback. v1 (the first runs) gave each failing example test's
name and its pytest message, cut by pytest's quiet mode (`[(1, 1), (2, ...4, 6)]`) and at 300
characters. v2 gives each failing test's code, which holds the call and the expected value, and
the message from pytest -vv, which shows the returned value in full, up to MAX_MESSAGE_CHARS.
"""

from __future__ import annotations

import ast
import re

from .sandbox import TestResult

FEEDBACK_VERSION = "v2"
MAX_MESSAGE_CHARS = 1500

SYSTEM = (
    "You are an expert Python programmer. Solve the task in Python 3.11 using only the standard library. "
    "Reply with a single ```python code block that contains the complete module: imports, any helpers, and "
    "the requested functions or classes. Do not include tests, example usage or explanations outside the block."
)

MAX_FEEDBACK_TESTS = 3


def first_messages(task_prompt: str) -> list[dict]:
    """Messages for the first attempt: the system prompt and the task prompt."""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task_prompt}]


def test_code(test_source: str, name: str) -> str:
    """The source of test function `name` in test_source, after the module-level constants and
    helpers it uses (such as `SERIES = [...]`), or "" if there is no such function."""
    try:
        tree = ast.parse(test_source)
    except SyntaxError:
        return ""
    func = next((n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == name), None)
    if func is None:
        return ""
    used = {n.id for n in ast.walk(func) if isinstance(n, ast.Name)}
    constants = [
        n
        for n in tree.body
        if (
            isinstance(n, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id in used for t in n.targets)
        )
        or (isinstance(n, ast.FunctionDef) and n is not func and n.name in used)
    ]
    return "\n".join(ast.get_source_segment(test_source, n) or "" for n in [*constants, func])


def failure_message(message: str) -> str:
    """pytest's -vv message without the trailing line-by-line diff, at most MAX_MESSAGE_CHARS."""
    message = re.split(r"\n\s*Full diff:", message.strip(), maxsplit=1)[0].rstrip()
    if len(message) > MAX_MESSAGE_CHARS:
        message = message[:MAX_MESSAGE_CHARS] + " [cut]"
    return message


def feedback(result: TestResult, test_source: str) -> str:
    """What the model is told after its code failed the public example tests (FEEDBACK_VERSION).
    test_source is the public test module, from which each failing test's code is quoted."""
    s = result.status
    if s == "no code":
        problem = "I could not find a ```python code block in your reply."
    elif s == "syntax error":
        problem = f"Your code does not compile: {result.detail}"
    elif s == "missing name":
        problem = f"Your code does not define: {result.detail}"
    elif s == "timeout":
        problem = "Running the examples did not finish within the time limit (an infinite loop or a very slow algorithm?)."
    elif s in ("import error", "error at import"):
        problem = f"Importing your module failed: {result.detail}"
    elif s == "crash":
        problem = "The test process exited before the examples finished (do not call exit() or os._exit())."
    else:
        blocks = []
        for t in result.failed_tests[:MAX_FEEDBACK_TESTS]:
            code = test_code(test_source, t["test"].split("[")[0])
            shown = f"```python\n{code}\n```\n" if code else ""
            msg = failure_message(t.get("message", ""))
            blocks.append(f"{t['test']}:\n{shown}{t.get('exc_type', '')}: {msg}")
        problem = (
            "Your code fails these example tests from the task. Each shows the test, then the "
            "error; in a failed assert, the left side is what your code returned:\n\n"
            + "\n\n".join(blocks)
        )
    return (
        problem
        + "\n\nFix the code. Reply with the complete corrected module in a single ```python block."
    )
