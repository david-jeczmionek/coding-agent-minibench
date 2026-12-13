import heapq
import itertools


class TaskQueue:
    def __init__(self):
        self._heap: list = []
        self._entries: dict = {}
        self._counter = itertools.count()

    def push(self, task, priority) -> None:
        if task in self._entries:
            self._entries.pop(task)[-1] = False
        entry = [priority, next(self._counter), task, True]
        self._entries[task] = entry
        heapq.heappush(self._heap, entry)

    def _discard_stale(self) -> None:
        while self._heap and not self._heap[0][-1]:
            heapq.heappop(self._heap)

    def pop(self):
        self._discard_stale()
        if not self._heap:
            raise IndexError("pop from an empty TaskQueue")
        _, _, task, _ = heapq.heappop(self._heap)
        del self._entries[task]
        return task

    def peek(self):
        self._discard_stale()
        if not self._heap:
            raise IndexError("peek at an empty TaskQueue")
        return self._heap[0][2]

    def remove(self, task) -> None:
        self._entries.pop(task)[-1] = False

    def priority(self, task):
        return self._entries[task][0]

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, task) -> bool:
        return task in self._entries
