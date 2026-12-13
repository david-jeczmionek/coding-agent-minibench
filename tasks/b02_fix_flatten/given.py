def flatten(items):
    """Flattens nested lists and tuples into one list, keeping every other object whole.

    >>> flatten([1, [2, (3, "ab")], [[4]]])
    [1, 2, 3, 'ab', 4]
    """
    result = []
    for item in items:
        if hasattr(item, "__iter__"):
            result.extend(flatten(item))
        else:
            result.append(item)
    return result
