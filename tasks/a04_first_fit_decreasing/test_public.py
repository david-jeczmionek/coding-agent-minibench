from solution import pack


def test_example():
    assert pack({"a": 4, "b": 8, "c": 1, "d": 4, "e": 2, "f": 1}, capacity=10) == [["b", "e"], ["a", "d", "c", "f"]]
