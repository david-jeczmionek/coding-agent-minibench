from solution import round_to_step


def test_example_tie_to_even_multiple():
    assert round_to_step(1.125, "0.05") == "1.10"


def test_example_float_as_written():
    assert round_to_step(2.675, "0.01") == "2.68"
