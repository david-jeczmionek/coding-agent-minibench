import pytest

from solution import format_table


def test_example():
    out = format_table(["name", "km2"], [["Lake Zurich", 88.66], ["Greifensee", 8.45]])
    assert out == ("name        | km2\n"
                   "------------+------\n"
                   "Lake Zurich | 88.66\n"
                   "Greifensee  |  8.45")


def test_header_only():
    assert format_table(["a", "bb"], []) == "a | bb\n--+---"


def test_none_and_int_and_bool():
    out = format_table(["id", "ok", "note"], [[7, True, None], [123, False, "x"]])
    assert out.split("\n") == ["id  | ok    | note", "----+-------+-----", "  7 | True  |", "123 | False | x"]


def test_negative_float_and_rounding():
    out = format_table(["v"], [[-1.5], [2.005], [10]])
    assert out.split("\n") == ["v", "-----", "-1.50", " 2.00", "   10"]


def test_cut_long_cells_and_headers():
    out = format_table(["a_very_long_header"], [["abcdefghij"], ["abc"]], max_width=6)
    assert out.split("\n") == ["a_ver…", "------", "abcde…", "abc"]


def test_exact_width_not_cut():
    out = format_table(["h"], [["abcdef"]], max_width=6)
    assert out.split("\n")[2] == "abcdef"


def test_no_trailing_spaces_and_no_final_newline():
    out = format_table(["left", "x"], [["a", ""], ["bbbbbb", None]])
    assert not out.endswith("\n")
    assert all(line == line.rstrip() for line in out.split("\n"))


def test_number_header_left_aligned():
    out = format_table(["n"], [[12345]])
    assert out.split("\n")[0] == "n"


@pytest.mark.parametrize("rows", [[[1]], [[1, 2, 3]]])
def test_wrong_row_length(rows):
    with pytest.raises(ValueError):
        format_table(["a", "b"], rows)


def test_max_width_too_small():
    with pytest.raises(ValueError):
        format_table(["a"], [["x"]], max_width=1)
