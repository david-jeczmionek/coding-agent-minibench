from solution import format_table


def test_example():
    out = format_table(["name", "km2"], [["Lake Zurich", 88.66], ["Greifensee", 8.45]])
    assert out == ("name        | km2\n"
                   "------------+------\n"
                   "Lake Zurich | 88.66\n"
                   "Greifensee  |  8.45")
