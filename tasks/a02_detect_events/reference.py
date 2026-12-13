def detect_events(values, threshold, min_length=1, max_gap=0):
    runs = []
    start = None
    for i, v in enumerate(values):
        hit = v is not None and v > threshold
        if hit and start is None:
            start = i
        elif not hit and start is not None:
            runs.append([start, i - 1])
            start = None
    if start is not None:
        runs.append([start, len(values) - 1])

    merged = []
    for run in runs:
        if merged:
            prev = merged[-1]
            gap = values[prev[1] + 1:run[0]]
            if len(gap) <= max_gap and all(v is not None for v in gap):
                prev[1] = run[1]
                continue
        merged.append(run)
    return [(s, e) for s, e in merged if e - s + 1 >= min_length]
