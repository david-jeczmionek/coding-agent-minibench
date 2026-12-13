import itertools
import time


class TTLCache:
    def __init__(self, max_size: int, ttl: float, clock=time.monotonic):
        if max_size < 1 or ttl <= 0:
            raise ValueError("max_size must be >= 1 and ttl > 0")
        self._max_size, self._ttl, self._clock = max_size, ttl, clock
        self._data: dict = {}  # key -> (expires_at, order, value)
        self._order = itertools.count()

    def _purge(self, now: float) -> None:
        for key in [k for k, (exp, _, _) in self._data.items() if now >= exp]:
            del self._data[key]

    def set(self, key, value, ttl=None) -> None:
        now = self._clock()
        self._purge(now)
        if key not in self._data and len(self._data) >= self._max_size:
            victim = min(self._data, key=lambda k: self._data[k][:2])
            del self._data[victim]
        self._data[key] = (now + (self._ttl if ttl is None else ttl), next(self._order), value)

    def get(self, key, default=None):
        entry = self._data.get(key)
        if entry is None or self._clock() >= entry[0]:
            return default
        return entry[2]

    def delete(self, key) -> None:
        self._data.pop(key, None)

    def __len__(self) -> int:
        self._purge(self._clock())
        return len(self._data)

    def __contains__(self, key) -> bool:
        entry = self._data.get(key)
        return entry is not None and self._clock() < entry[0]
