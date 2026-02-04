import time
from collections import deque
from typing import Deque, Dict, Iterable, List


class RingBuffer:
    """Time-aware circular queue that keeps incoming events for a sliding window."""

    def __init__(self, time_span_seconds: int) -> None:
        self.time_span_seconds = time_span_seconds
        self._buffer: Deque[Dict] = deque()

    def append(self, entry: Dict) -> None:
        timestamp = entry.get("timestamp", time.time())
        entry["timestamp"] = timestamp
        self._buffer.append(entry)
        self._evict(timestamp)

    def extend(self, entries: Iterable[Dict]) -> None:
        for entry in entries:
            self.append(entry)

    def _evict(self, now: float) -> None:
        threshold = now - self.time_span_seconds
        while self._buffer and self._buffer[0]["timestamp"] < threshold:
            self._buffer.popleft()

    def sliding_rate(self) -> float:
        """Average number of events per second inside the window."""
        if len(self._buffer) < 2:
            return 0.0
        span = self._buffer[-1]["timestamp"] - self._buffer[0]["timestamp"]
        span = span or 1.0
        return len(self._buffer) / span

    def to_feature_matrix(self, feature_keys: List[str]) -> List[List[float]]:
        matrix = []
        for event in self._buffer:
            row = [float(event.get(key, 0.0)) for key in feature_keys]
            matrix.append(row)
        return matrix

    def __len__(self) -> int:
        return len(self._buffer)

    def __iter__(self) -> Iterable[Dict]:
        return iter(self._buffer)
