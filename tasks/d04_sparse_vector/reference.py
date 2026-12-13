class SparseVector:
    def __init__(self, length: int, entries: dict | None = None):
        self._length = length
        self._data: dict = {}
        for i, value in (entries or {}).items():
            self[i] = value

    def _check(self, i: int) -> None:
        if not 0 <= i < self._length:
            raise IndexError(f"index {i} out of range for length {self._length}")

    def __getitem__(self, i: int):
        self._check(i)
        return self._data.get(i, 0)

    def __setitem__(self, i: int, value) -> None:
        self._check(i)
        if value == 0:
            self._data.pop(i, None)
        else:
            self._data[i] = value

    def __len__(self) -> int:
        return self._length

    @property
    def nnz(self) -> int:
        return len(self._data)

    def items(self) -> list[tuple[int, float]]:
        return sorted(self._data.items())

    def _same_length(self, other: "SparseVector") -> None:
        if len(other) != self._length:
            raise ValueError("vector lengths differ")

    def dot(self, other: "SparseVector"):
        self._same_length(other)
        small, big = (self._data, other._data) if len(self._data) <= len(other._data) else (other._data, self._data)
        return sum(v * big[i] for i, v in small.items() if i in big)

    def _combine(self, other: "SparseVector", sign: int) -> "SparseVector":
        self._same_length(other)
        out = SparseVector(self._length, self._data)
        for i, v in other._data.items():
            out[i] = out._data.get(i, 0) + sign * v
        return out

    def __add__(self, other: "SparseVector") -> "SparseVector":
        return self._combine(other, 1)

    def __sub__(self, other: "SparseVector") -> "SparseVector":
        return self._combine(other, -1)

    def __mul__(self, k) -> "SparseVector":
        if isinstance(k, SparseVector):
            return NotImplemented
        return SparseVector(self._length, {i: v * k for i, v in self._data.items()})

    __rmul__ = __mul__

    def __eq__(self, other) -> bool:
        if not isinstance(other, SparseVector):
            return NotImplemented
        return self._length == other._length and self._data == other._data
