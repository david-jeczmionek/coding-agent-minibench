def flatten(items):
    """Flattens nested lists and tuples into one list, keeping every other object whole.

    Iterative (explicit stack of iterators), so the nesting depth is not limited by recursion.
    """
    result = []
    stack = [iter(items)]
    while stack:
        for item in stack[-1]:
            if isinstance(item, (list, tuple)):
                stack.append(iter(item))
                break
            result.append(item)
        else:
            stack.pop()
    return result
