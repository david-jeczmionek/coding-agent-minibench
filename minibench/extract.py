"""Finds the solution code in a model reply.

Models wrap code in Markdown fences, sometimes several (a solution, then a usage example or a
test). The rule: among the Python fences, take the last one that defines every entry point; if
none does, join all Python fences (helpers and class split across blocks); if there is no fence,
use the whole reply when it compiles. A reply cut off by the token limit can end inside an open
fence, which is still extracted (and then usually fails to compile).
"""
from __future__ import annotations

import re

_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+.-]*)[^\n]*\n(.*?)(?:\n[ \t]*```|\Z)", re.S)
_PYTHON = {"python", "py", "python3", "py3", ""}


def _defines(code: str, name: str) -> bool:
    return re.search(rf"^\s*(?:async\s+def|def|class)\s+{re.escape(name)}\b|^{re.escape(name)}\s*[:=]", code, re.M) is not None


def extract_code(reply: str, entry_points: tuple[str, ...] | list[str] = ()) -> tuple[str, str]:
    """Returns (code, method); method is one of "fence", "joined", "raw", "none"."""
    blocks = [body for lang, body in _FENCE.findall(reply) if lang.lower() in _PYTHON]
    if blocks:
        complete = [b for b in blocks if all(_defines(b, n) for n in entry_points)]
        if complete:
            return complete[-1].strip("\n") + "\n", "fence"
        return "\n\n".join(b.strip("\n") for b in blocks) + "\n", "joined"
    text = reply.strip()
    if text:
        try:
            compile(text, "reply", "exec")
            return text + "\n", "raw"
        except (SyntaxError, ValueError):
            pass
    return "", "none"


def has_complete_solution(text: str, entry_points: tuple[str, ...] | list[str]) -> bool:
    """True once the reply contains a closed Python fence that defines every entry point: the
    point where generation can stop without changing what extract_code returns in almost all
    replies (it would differ only if the model wrote a second, corrected solution after the first)."""
    for lang, body in _CLOSED_FENCE.findall(text):
        if lang.lower() in _PYTHON and all(_defines(body, n) for n in entry_points):
            return True
    return False


_CLOSED_FENCE = re.compile(r"```[ \t]*([A-Za-z0-9_+.-]*)[^\n]*\n(.*?)\n[ \t]*```", re.S)
