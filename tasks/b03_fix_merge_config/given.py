def merge_config(base, override={}):
    """Returns a new config: override merged into base, recursively for nested dicts.

    Keys in override win. A value of None in override deletes the key (at any level).
    Neither input is modified.
    """
    result = base
    for key, value in override.items():
        if value is None:
            del result[key]
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_config(result[key], value)
        else:
            result[key] = value
    return result
