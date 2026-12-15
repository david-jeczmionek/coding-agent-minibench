"""Reading of the JSON-lines result files."""

from __future__ import annotations

import json
from pathlib import Path


def read_jsonl(path: Path) -> list[dict]:
    """Return the records of a JSON-lines file, one dict per line.

    Iterates the file object (newline-delimited) rather than `str.splitlines`, which would also
    split on Unicode separators that can occur inside model replies.
    """
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]
