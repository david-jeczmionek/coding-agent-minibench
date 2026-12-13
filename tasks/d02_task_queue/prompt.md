Write a class `TaskQueue`: a priority queue of unique, hashable tasks whose priority can change.

- `push(task, priority)`: queue a task. If the task is already queued, its priority is replaced instead (the queue still holds it once).
- `pop()`: remove and return the task with the lowest priority. Among equal priorities, the task pushed earliest is served first; updating a task's priority with `push` counts as pushing it again. Raise `IndexError` if the queue is empty.
- `peek()`: like `pop()` but without removing the task.
- `remove(task)`: remove a queued task; raise `KeyError` if it is not queued.
- `priority(task)`: the task's current priority; raise `KeyError` if it is not queued.
- `len(q)` and `task in q`.
- Tasks are never compared with each other (they may be of different, non-comparable types). Operations should be faster than O(n) on large queues where possible.

Example:
```python
>>> q = TaskQueue()
>>> q.push("tile-7", 3); q.push("tile-2", 1); q.push("tile-9", 3)
>>> q.push("tile-7", 0)
>>> [q.pop() for _ in range(3)]
['tile-7', 'tile-2', 'tile-9']
```
