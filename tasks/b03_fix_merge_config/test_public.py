from solution import merge_config


def test_example():
    out = merge_config({"a": 1, "db": {"host": "x", "port": 1}}, {"db": {"port": 2}, "a": None})
    assert out == {"db": {"host": "x", "port": 2}}
