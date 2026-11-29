"""Conservative in-process priority queue for local workloads."""

import heapq
import threading
import uuid
from dataclasses import dataclass, field

_PRIORITY = {"foreground": 0, "background": 10, "opportunistic": 20}


class QueueFullError(RuntimeError):
    pass


@dataclass(frozen=True)
class Workload:
    workload_id: str
    category: str
    priority: str
    payload: dict = field(default_factory=dict)


class WorkloadScheduler:
    def __init__(self, max_pending=100):
        if max_pending < 1:
            raise ValueError("max_pending must be at least 1.")
        self.max_pending = max_pending
        self._queue = []
        self._sequence = 0
        self._lock = threading.Lock()

    def enqueue(self, category, priority="background", payload=None):
        if priority not in _PRIORITY:
            raise ValueError(f"Unsupported workload priority: {priority}")
        if not category.strip():
            raise ValueError("A workload category is required.")
        with self._lock:
            if len(self._queue) >= self.max_pending:
                raise QueueFullError("The local workload queue is full.")
            workload = Workload(uuid.uuid4().hex, category, priority, payload or {})
            heapq.heappush(
                self._queue, (_PRIORITY[priority], self._sequence, workload)
            )
            self._sequence += 1
            return workload

    def next_workload(self):
        with self._lock:
            return heapq.heappop(self._queue)[2] if self._queue else None

    @property
    def pending_count(self):
        with self._lock:
            return len(self._queue)
