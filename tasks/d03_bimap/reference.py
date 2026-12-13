class BiMap:
    def __init__(self, pairs=None):
        self._forward: dict = {}
        self._backward: dict = {}
        for key, value in pairs or []:
            self[key] = value

    def __setitem__(self, key, value) -> None:
        if value in self._backward and self._backward[value] != key:
            raise ValueError(f"value {value!r} is already mapped from {self._backward[value]!r}")
        if key in self._forward:
            del self._backward[self._forward[key]]
        self._forward[key] = value
        self._backward[value] = key

    def __getitem__(self, key):
        return self._forward[key]

    def __delitem__(self, key) -> None:
        value = self._forward.pop(key)
        del self._backward[value]

    def __len__(self) -> int:
        return len(self._forward)

    def __contains__(self, key) -> bool:
        return key in self._forward

    def __iter__(self):
        return iter(list(self._forward))

    def key_of(self, value):
        return self._backward[value]

    def inverse(self) -> "BiMap":
        return BiMap((v, k) for k, v in self._forward.items())
