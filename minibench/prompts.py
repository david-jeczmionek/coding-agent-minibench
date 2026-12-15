"""Prompts for the first attempt and for repair rounds.

Repair rounds only ever show the results of the PUBLIC tests, which are the examples already in
the task prompt. Hidden-test names, inputs and messages never reach the model.
"""

from __future__ import annotations

from .sandbox import TestResult

SYSTEM = (
    "You are an expert Python programmer. Solve the task in Python 3.11 using only the standard library. "
    "Reply with a single ```python code block that contains the complete module: imports, any helpers, and "
    "the requested functions or classes. Do not include tests, example usage or explanations outside the block."
)

MAX_FEEDBACK_TESTS = 3


def first_messages(task_prompt: str) -> list[dict]:
    """Messages for the first attempt: the system prompt and the task prompt."""
    return [{"role": "system", "content": SYSTEM}, {"role": "user", "content": task_prompt}]


def feedback(result: TestResult) -> str:
    """What the model is told after its code failed the public example tests."""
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
        lines = []
        for t in result.failed_tests[:MAX_FEEDBACK_TESTS]:
            msg = t.get("message", "").strip().replace("\n", " ")
            lines.append(f"- {t['test']}: {t.get('exc_type', '')}: {msg[:300]}")
        problem = "Your code fails these example tests from the task:\n" + "\n".join(lines)
    return (
        problem
        + "\nFix the code. Reply with the complete corrected module in a single ```python block."
    )
