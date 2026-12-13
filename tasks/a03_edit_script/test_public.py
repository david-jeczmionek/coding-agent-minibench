from solution import apply_script, edit_script


def test_example_apply():
    assert apply_script(list("abc"), [("keep", "a"), ("delete", "b"), ("keep", "c"), ("insert", "d")]) == ["a", "c", "d"]


def test_example_kitten():
    script = edit_script(list("kitten"), list("sitting"))
    assert apply_script(list("kitten"), script) == list("sitting")
    assert sum(op != "keep" for op, _ in script) == 5
