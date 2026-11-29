"""Conservative in-process priority queue for local workloads."""

import heapq
import threading
import time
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

    def peek(self):
        with self._lock:
            return self._queue[0][2] if self._queue else None

    def discard(self, workload_id):
        with self._lock:
            self._queue = [entry for entry in self._queue if entry[2].workload_id != workload_id]
            heapq.heapify(self._queue)

    @property
    def pending_count(self):
        with self._lock:
            return len(self._queue)


def valid_priority(value):
    return isinstance(value, str) and value in _PRIORITY


class InferenceAdmission:
    """One active inference per API process, bounded priority waiting.

    Only scheduling metadata enters the queue; request bodies stay in handlers.
    Running inference is never preempted. Keep one pending place for foreground.
    """

    def __init__(self, max_pending=4, wait_seconds=30):
        if max_pending < 2 or not 0 < wait_seconds <= 60:
            raise ValueError("Invalid inference admission limits.")
        self._queue = WorkloadScheduler(max_pending=max_pending)
        self._condition = threading.Condition()
        self._active = False
        self.wait_seconds = wait_seconds

    def acquire(self, priority="foreground"):
        if not valid_priority(priority):
            raise ValueError("Unsupported workload priority.")
        with self._condition:
            if not self._active and self._queue.pending_count == 0:
                self._active = True
                return True
            if priority != "foreground" and self._queue.pending_count >= self._queue.max_pending - 1:
                return False
            try:
                ticket = self._queue.enqueue("text-generation", priority)
            except QueueFullError:
                return False
            deadline = time.monotonic() + self.wait_seconds
            try:
                while True:
                    remaining = deadline - time.monotonic()
                    if remaining <= 0:
                        return False
                    if not self._active and self._queue.peek() == ticket:
                        self._queue.next_workload()
                        self._active = True
                        return True
                    self._condition.wait(remaining)
            finally:
                self._queue.discard(ticket.workload_id)
                self._condition.notify_all()

    def release(self):
        with self._condition:
            if not self._active:
                raise RuntimeError("No active inference.")
            self._active = False
            self._condition.notify_all()

    def snapshot(self):
        with self._condition:
            return {"active": int(self._active), "pending": self._queue.pending_count,
                    "max_active": 1, "max_pending": self._queue.max_pending,
                    "wait_seconds": self.wait_seconds}
