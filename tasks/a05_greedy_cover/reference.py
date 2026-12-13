def choose_scenes(target: set[int], scenes: dict[str, set[int]]) -> list[str]:
    uncovered = set(target)
    reachable = set().union(*scenes.values()) if scenes else set()
    missing = uncovered - reachable
    if missing:
        raise ValueError(f"cell {min(missing)} is not covered by any scene")
    picked: list[str] = []
    available = dict(scenes)
    while uncovered:
        name = min(available, key=lambda s: (-len(available[s] & uncovered), len(available[s]), s))
        picked.append(name)
        uncovered -= available.pop(name)
    return picked
