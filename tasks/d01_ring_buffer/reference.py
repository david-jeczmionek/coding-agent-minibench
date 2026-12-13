class RingBuffer:
    def __init__(self, capacity: int):
        if not isinstance(capacity, int) or isinstance(capacity, bool) or capacity <= 0:
            raise ValueError("capacity must be a positive int")
        self._capacity = capacity
        self._data: list = [None] * capacity
        self._start = 0
        self._size = 0

    def append(self, item) -> None:
        end = (self._start + self._size) % self._capacity
        self._data[end] = item
        if self._size == self._capacity:
            self._start = (self._start + 1) % self._capacity
        else:
            self._size += 1

    def __len__(self) -> int:
        return self._size

    @property
    def full(self) -> bool:
        return self._size == self._capacity

    def __getitem__(self, i: int):
        if i < 0:
            i += self._size
        if not 0 <= i < self._size:
            raise IndexError("ring buffer index out of range")
        return self._data[(self._start + i) % self._capacity]

    def __iter__(self):
        for i in range(self._size):
            yield self._data[(self._start + i) % self._capacity]

    def clear(self) -> None:
        self._data = [None] * self._capacity
        self._start = self._size = 0
