def count_close_pairs(values, max_diff):
    """Number of index pairs i < j with abs(values[i] - values[j]) <= max_diff."""
    count = 0
    for i in range(len(values)):
        for j in range(i + 1, len(values)):
            if abs(values[i] - values[j]) <= max_diff:
                count += 1
    return count
