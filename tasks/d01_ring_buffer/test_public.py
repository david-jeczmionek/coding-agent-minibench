from solution import RingBuffer


def test_example():
    b = RingBuffer(3)
    for x in [1, 2, 3, 4]:
        b.append(x)
    assert (list(b), b[0], b[-1], len(b), b.full) == ([2, 3, 4], 2, 4, 3, True)
