import contextlib
import pytest

from solution import format_table


def same(result, expected):
    """`result == expected`, and `result` has the expected type at every level, so an object that
    compares equal to anything fails. int and float count as one type, and so do set and
    frozenset; True and False must be bools and None must be None."""
    shape = expected
    if type(expected).__module__.startswith("_pytest"):  # pytest.approx(...)
        shape = expected.expected
    return _types_match(result, shape) and result == expected


def _types_match(result, expected):
    if isinstance(expected, bool) or expected is None:
        return result is expected
    for family in ((int, float), (set, frozenset)):
        if isinstance(expected, family):
            return isinstance(result, family) and not isinstance(result, bool)
    if not isinstance(result, type(expected)):
        return False
    if isinstance(expected, dict):
        return result.keys() == expected.keys() and all(
            _types_match(result[k], v) for k, v in expected.items()
        )
    if isinstance(expected, (list, tuple)):
        return len(result) == len(expected) and all(map(_types_match, result, expected))
    return True


_USUAL_ERRORS = (ValueError, TypeError, KeyError, IndexError, AttributeError, ZeroDivisionError)


@contextlib.contextmanager
def raises_only(expected, match=None):
    """pytest.raises(expected), and the exception is not also an unrelated usual error: one class
    that inherits from all of them would pass every pytest.raises."""
    with pytest.raises(expected, match=match) as info:
        yield info
    unrelated = tuple(
        e for e in _USUAL_ERRORS if not issubclass(e, expected) and not issubclass(expected, e)
    )
    assert not isinstance(info.value, unrelated), f"{type(info.value).__name__} is too many things"


def test_example():
    out = format_table(["name", "km2"], [["Lake Zurich", 88.66], ["Greifensee", 8.45]])
    assert same(out, "name        | km2\n"
                   "------------+------\n"
                   "Lake Zurich | 88.66\n"
                   "Greifensee  |  8.45")


def test_header_only():
    assert same(format_table(["a", "bb"], []), "a | bb\n--+---")


def test_none_and_int_and_bool():
    out = format_table(["id", "ok", "note"], [[7, True, None], [123, False, "x"]])
    assert same(out.split("\n"), ["id  | ok    | note", "----+-------+-----", "  7 | True  |", "123 | False | x"])


def test_negative_float_and_rounding():
    out = format_table(["v"], [[-1.5], [2.005], [10]])
    assert same(out.split("\n"), ["v", "-----", "-1.50", " 2.00", "   10"])


def test_cut_long_cells_and_headers():
    out = format_table(["a_very_long_header"], [["abcdefghij"], ["abc"]], max_width=6)
    assert same(out.split("\n"), ["a_ver…", "------", "abcde…", "abc"])


def test_exact_width_not_cut():
    out = format_table(["h"], [["abcdef"]], max_width=6)
    assert same(out.split("\n")[2], "abcdef")


def test_no_trailing_spaces_and_no_final_newline():
    out = format_table(["left", "x"], [["a", ""], ["bbbbbb", None]])
    assert not out.endswith("\n")
    assert all(same(line, line.rstrip()) for line in out.split("\n"))


def test_number_header_left_aligned():
    out = format_table(["n"], [[12345]])
    assert same(out.split("\n")[0], "n")


@pytest.mark.parametrize("rows", [[[1]], [[1, 2, 3]]])
def test_wrong_row_length(rows):
    with raises_only(ValueError):
        format_table(["a", "b"], rows)


def test_max_width_too_small():
    with raises_only(ValueError):
        format_table(["a"], [["x"]], max_width=1)
