def max_depth(tree):
    """Depth of a nested structure of lists and dicts.

    A value that is not a list or dict has depth 0; an empty list or dict has depth 1; otherwise
    the depth is 1 + the largest depth of its elements (for a dict, of its values).
    """
    if isinstance(tree, list):
        return 1 + max((max_depth(x) for x in tree), default=0)
    if isinstance(tree, dict):
        return 1 + max((max_depth(v) for v in tree.values()), default=0)
    return 0
