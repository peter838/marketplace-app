"""Performance Monitoring and Metrics Collection."""
import time
import functools
import asyncio
from typing import Callable, Optional
from collections import defaultdict
from dataclasses import dataclass, field
from datetime import datetime, timedelta

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class MetricPoint:
    timestamp: datetime
    value: float
    labels: dict = field(default_factory=dict)


@dataclass  
class MetricSummary:
    count: int = 0
    sum: float = 0.0
    min: float = float('inf')
    max: float = 0.0
    avg: float = 0.0


class PerformanceMonitor:
    def __init__(self, max_history: int = 10000):
        self._metrics: dict = defaultdict(list)
        self._max_history = max_history
        self._lock = asyncio.Lock()
    
    async def record(self, metric_name: str, value: float, labels: Optional[dict] = None):
        async with self._lock:
            point = MetricPoint(
                timestamp=datetime.utcnow(),
                value=value,
                labels=labels or {}
            )
            self._metrics[metric_name].append(point)
            if len(self._metrics[metric_name]) > self._max_history:
                self._metrics[metric_name] = self._metrics[metric_name][-self._max_history:]
    
    def get_summary(self, metric_name: str, minutes: int = 5):
        cutoff = datetime.utcnow() - timedelta(minutes=minutes)
        points = [p for p in self._metrics.get(metric_name, []) if p.timestamp > cutoff]
        if not points:
            return MetricSummary()
        values = sorted([p.value for p in points])
        count = len(values)
        total = sum(values)
        return MetricSummary(
            count=count, sum=total, min=min(values), max=max(values),
            avg=total / count
        )


_monitor: Optional[PerformanceMonitor] = None


def get_monitor():
    global _monitor
    if _monitor is None:
        _monitor = PerformanceMonitor()
    return _monitor


def timed(metric_name: str, labels: Optional[dict] = None):
    def decorator(func: Callable):
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.perf_counter()
            try:
                return await func(*args, **kwargs)
            finally:
                elapsed = (time.perf_counter() - start) * 1000
                await get_monitor().record(metric_name, elapsed, labels)
        return async_wrapper
    return decorator
