import copy


def merge_config(base, override=None):
    """Returns a new config: override merged into base, recursively for nested dicts.

    Keys in override win. A value of None in override deletes the key (at any level).
    Neither input is modified and the result shares no mutable object with them.
    """
    result = copy.deepcopy(base)
    for key, value in (override or {}).items():
        if value is None:
            result.pop(key, None)
        elif isinstance(value, dict) and isinstance(result.get(key), dict):
            result[key] = merge_config(result[key], value)
        else:
            result[key] = copy.deepcopy(value)
    return result
