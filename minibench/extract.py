"""Finds the solution code in a model reply.

Models wrap code in Markdown fences, sometimes several (a solution, then a usage example or a
test). The rule: among the Python fences, take the last one that defines every entry point and
compiles; failing that, the last one that defines every entry point; if none does, join all
Python fences (helpers and class split across blocks); if there is no fence, use the whole reply
when it compiles. A reply cut off by the token limit can end inside an open fence, which is still
extracted (and then usually fails to compile).

Fences are parsed line by line, close to CommonMark: a closing fence is a line of at least as many
backticks as the opening one with nothing else on it, indented at most 3 spaces more than the
opening fence. That matters because models copy the prompt's fenced ``>>>`` examples into their
docstrings: an indented "```python" or "```" line inside a docstring is code, not the end of the
block. A regex that closes the block at the first "```" anywhere cuts such a solution in half.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

_PYTHON = {"python", "py", "python3", "py3", ""}
_OPEN = re.compile(r"^(?P<indent>[ \t]*)(?P<ticks>`{3,}|~{3,})[ \t]*(?P<lang>[^`\s]*)[^`\n]*$")


@dataclass(frozen=True)
class Block:
    """A fenced code block of a model reply: its language tag, body and whether it was closed."""

    lang: str
    body: str
    closed: bool


def _expand(indent: str) -> int:
    return len(indent.expandtabs(4))


def fenced_blocks(reply: str) -> list[Block]:
    """Every fenced block in reply, in order. An unclosed last block runs to the end of the text."""
    blocks: list[Block] = []
    lines = reply.split("\n")
    i = 0
    while i < len(lines):
        m = _OPEN.match(lines[i])
        if not m:
            i += 1
            continue
        indent, ticks, lang = _expand(m["indent"]), m["ticks"], m["lang"].lower()
        close = re.compile(rf"^[ \t]*{re.escape(ticks[0])}{{{len(ticks)},}}[ \t]*$")
        body, j, closed = [], i + 1, False
        while j < len(lines):
            line = lines[j]
            if close.match(line) and _expand(line[: len(line) - len(line.lstrip())]) <= indent + 3:
                closed = True
                break
            # strip the fence's own indentation (a fence inside a Markdown list item)
            k = 0
            while k < len(line) and k < indent and line[k] == " ":
                k += 1
            body.append(line[k:])
            j += 1
        blocks.append(Block(lang=lang, body="\n".join(body), closed=closed))
        i = j + 1
    return blocks


def _defines(code: str, name: str) -> bool:
    return (
        re.search(
            rf"^\s*(?:async\s+def|def|class)\s+{re.escape(name)}\b|^{re.escape(name)}\s*[:=]",
            code,
            re.M,
        )
        is not None
    )


def _compiles(code: str) -> bool:
    try:
        compile(code, "solution.py", "exec")
        return True
    except (SyntaxError, ValueError):
        return False


def python_blocks(reply: str) -> list[str]:
    """Bodies of the Python-tagged (or untagged) fenced blocks of `reply`, in order."""
    return [b.body for b in fenced_blocks(reply) if b.lang in _PYTHON]


def extract_code(reply: str, entry_points: tuple[str, ...] | list[str] = ()) -> tuple[str, str]:
    """Returns (code, method); method is one of "fence", "joined", "raw", "none"."""
    blocks = python_blocks(reply)
    if blocks:
        complete = [b for b in blocks if all(_defines(b, n) for n in entry_points)]
        if complete:
            compiling = [b for b in complete if _compiles(b)]
            return (compiling or complete)[-1].strip("\n") + "\n", "fence"
        return "\n\n".join(b.strip("\n") for b in blocks) + "\n", "joined"
    text = reply.strip()
    if text and _compiles(text):
        return text + "\n", "raw"
    return "", "none"


def has_complete_solution(text: str, entry_points: tuple[str, ...] | list[str]) -> bool:
    """True once the reply contains a closed Python fence that defines every entry point and
    compiles: the point where generation can stop without changing what extract_code returns,
    unless the model would have written a second, corrected solution after the first (the
    system prompt asks for a single block). A closed block that does not compile does not stop
    the stream, so a model that notices its own mistake can still write the fixed version."""
    return any(
        b.closed
        and b.lang in _PYTHON
        and all(_defines(b.body, n) for n in entry_points)
        and _compiles(b.body)
        for b in fenced_blocks(text)
    )
