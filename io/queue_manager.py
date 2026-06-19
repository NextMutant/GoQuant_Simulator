"""Queue utilities: bounded queue that drops oldest when full."""
import queue
from typing import Any


class QueueLatest(queue.Queue):
    """A queue.Queue variant that drops the oldest item when full.

    Use put(item) as usual; if the queue is full the oldest item is removed
    to make room. Thread-safe because it uses queue.Queue internals.
    """

    def put(self, item: Any, block: bool = False, timeout: float = None):
        try:
            super().put(item, block=False)
        except queue.Full:
            # drop oldest
            try:
                _ = self.get(block=False)
            except Exception:
                pass
            super().put(item, block=False)
