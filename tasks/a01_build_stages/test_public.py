from solution import build_stages


def test_example():
    deps = {"app": ["lib", "requests"], "lib": ["core"], "core": [], "cli": ["core"]}
    assert build_stages(deps) == [["core"], ["cli", "lib"], ["app"]]
