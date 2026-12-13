class CycleError(ValueError):
    def __init__(self, packages: list[str]):
        super().__init__(f"cannot build (dependency cycle): {', '.join(packages)}")
        self.packages = packages


def build_stages(deps: dict[str, list[str]]) -> list[list[str]]:
    remaining = {pkg: {d for d in ds if d in deps} for pkg, ds in deps.items()}
    stages: list[list[str]] = []
    while remaining:
        ready = sorted(pkg for pkg, ds in remaining.items() if not ds)
        if not ready:
            raise CycleError(sorted(remaining))
        stages.append(ready)
        for pkg in ready:
            del remaining[pkg]
        done = set(ready)
        for ds in remaining.values():
            ds -= done
    return stages
