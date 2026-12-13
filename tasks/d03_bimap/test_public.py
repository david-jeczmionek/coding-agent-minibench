from solution import BiMap


def test_example():
    m = BiMap([("CH", "Switzerland"), ("FR", "France")])
    assert (m.key_of("France"), m["CH"], list(m.inverse())) == ("FR", "Switzerland", ["Switzerland", "France"])
