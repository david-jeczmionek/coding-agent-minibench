def max_depth(tree):
    """Depth of a nested structure of lists and dicts, computed with an explicit stack."""
    best = 0
    stack = [(tree, 1)]
    while stack:
        node, depth = stack.pop()
        if isinstance(node, list):
            children = node
        elif isinstance(node, dict):
            children = node.values()
        else:
            continue
        best = max(best, depth)
        stack.extend((child, depth + 1) for child in children)
    return best
