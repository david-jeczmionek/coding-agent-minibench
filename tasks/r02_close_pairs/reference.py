def count_close_pairs(values, max_diff):
    """Number of index pairs i < j with abs(values[i] - values[j]) <= max_diff.

    Sort, then slide a window: for each right end, move the left end until the difference fits.
    The test is the original expression (b - a) <= max_diff, never a + max_diff >= b, which can
    round differently for floats. In sorted order b - a equals abs(a - b) exactly.
    """
    if max_diff < 0:
        return 0
    xs = sorted(values)
    count, left = 0, 0
    for right, b in enumerate(xs):
        while b - xs[left] > max_diff:
            left += 1
        count += right - left
    return count
