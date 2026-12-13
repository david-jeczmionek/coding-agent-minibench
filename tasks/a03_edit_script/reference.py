def apply_script(a: list, script: list[tuple]) -> list:
    out, i = [], 0
    for op, x in script:
        if op == "insert":
            out.append(x)
        elif op in ("keep", "delete"):
            if i >= len(a) or a[i] != x:
                raise ValueError(f"{op} {x!r} does not match position {i}")
            if op == "keep":
                out.append(x)
            i += 1
        else:
            raise ValueError(f"unknown operation {op!r}")
    if i != len(a):
        raise ValueError("items of a left over")
    return out


def edit_script(a: list, b: list) -> list[tuple]:
    n, m = len(a), len(b)
    # lcs[i][j] = length of the longest common subsequence of a[i:] and b[j:]
    lcs = [[0] * (m + 1) for _ in range(n + 1)]
    for i in range(n - 1, -1, -1):
        row, below = lcs[i], lcs[i + 1]
        for j in range(m - 1, -1, -1):
            row[j] = below[j + 1] + 1 if a[i] == b[j] else max(below[j], row[j + 1])
    script, i, j = [], 0, 0
    while i < n or j < m:
        if i < n and j < m and a[i] == b[j] and lcs[i][j] == lcs[i + 1][j + 1] + 1:
            script.append(("keep", a[i]))
            i, j = i + 1, j + 1
        elif i < n and (j == m or lcs[i + 1][j] >= lcs[i][j + 1]):
            script.append(("delete", a[i]))
            i += 1
        else:
            script.append(("insert", b[j]))
            j += 1
    return script
