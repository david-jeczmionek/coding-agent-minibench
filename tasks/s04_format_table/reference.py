def _text(value) -> str:
    if value is None:
        return ""
    if isinstance(value, float):
        return f"{value:.2f}"
    return str(value)


def _is_number(value) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool)


def format_table(headers: list[str], rows: list[list], max_width: int = 20) -> str:
    if max_width < 2:
        raise ValueError("max_width must be at least 2")
    for row in rows:
        if len(row) != len(headers):
            raise ValueError("every row needs one cell per header")

    def cut(text: str) -> str:
        return text if len(text) <= max_width else text[:max_width - 1] + "…"

    head = [cut(str(h)) for h in headers]
    body = [[(cut(_text(v)), _is_number(v)) for v in row] for row in rows]
    widths = [max([len(head[i])] + [len(r[i][0]) for r in body]) for i in range(len(headers))]
    lines = [" | ".join(h.ljust(w) for h, w in zip(head, widths)), "-+-".join("-" * w for w in widths)]
    for r in body:
        lines.append(" | ".join(t.rjust(w) if num else t.ljust(w) for (t, num), w in zip(r, widths)))
    return "\n".join(line.rstrip() for line in lines)
