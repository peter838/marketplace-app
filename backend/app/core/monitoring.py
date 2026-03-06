"""Monitoring and metrics collection."""
import time
from contextlib import contextmanager
from typing import Dict, Optional, Callable
from dataclasses import dataclass, field
from collections import defaultdict
import threading

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class Metric:
    name: str
    value: float
    timestamp: float
    tags: Dict[str, str] = field(default_factory=dict)


class MetricsCollector:
    """In-memory metrics collector with Prometheus-style export."""
    
    def __init__(self):
        self._counters: Dict[str, float] = defaultdict(float)
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, list] = defaultdict(list)
        self._lock = threading.Lock()
    
    def increment(self, name: str, value: float = 1.0, tags: Optional[Dict[str, str]] = None):
        """Increment a counter metric."""
        with self._lock:
            key = self._format_key(name, tags)
            self._counters[key] += value
    
    def gauge(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Set a gauge metric."""
        with self._lock:
            key = self._format_key(name, tags)
            self._gauges[key] = value
    
    def histogram(self, name: str, value: float, tags: Optional[Dict[str, str]] = None):
        """Record a histogram observation."""
        with self._lock:
            key = self._format_key(name, tags)
            self._histograms[key].append(value)
            # Keep only last 1000 values
            if len(self._histograms[key]) > 1000:
                self._histograms[key] = self._histograms[key][-1000:]
    
    def _format_key(self, name: str, tags: Optional[Dict[str, str]]) -> str:
        if not tags:
            return name
        tag_str = ",".join(f"{k}=\x27{v}\x27" for k, v in sorted(tags.items()))
        return f"{name}{{{tag_str}}}"
    
    def export_prometheus(self) -> str:
        """Export metrics in Prometheus format."""
        lines = []
        
        with self._lock:
            # Counters
            for key, value in self._counters.items():
                lines.append(f"# TYPE {key.split(\x27{\x27)[0]} counter")
                lines.append(f"{key} {value}")
            
            # Gauges
            for key, value in self._gauges.items():
                lines.append(f"# TYPE {key.split(\x27{\x27)[0]} gauge")
                lines.append(f"{key} {value}")
            
            # Histograms
            for key, values in self._histograms.items():
                if values:
                    lines.append(f"# TYPE {key.split(\x27{\x27)[0]} histogram")
                    lines.append(f"{key}_count {len(values)}")
                    lines.append(f"{key}_sum {sum(values)}")
                    lines.append(f"{key}_avg {sum(values)/len(values):.2f}")
        
        return "\n".join(lines)


# Global metrics collector
metrics = MetricsCollector()


@contextmanager
def timed(metric_name: str, tags: Optional[Dict[str, str]] = None):
    """Context manager to time operations."""
    start = time.time()
    try:
        yield
    finally:
        duration = time.time() - start
        metrics.histogram(metric_name, duration, tags)


def track_api_call(endpoint: str, method: str, status_code: int, duration: float):
    """Track API call metrics."""
    tags = {"endpoint": endpoint, "method": method, "status": str(status_code)}
    metrics.increment("api_calls_total", 1, tags)
    metrics.histogram("api_request_duration_seconds", duration, tags)


def track_db_query(operation: str, table: str, duration: float):
    """Track database query metrics."""
    tags = {"operation": operation, "table": table}
    metrics.increment("db_queries_total", 1, tags)
    metrics.histogram("db_query_duration_seconds", duration, tags)


def track_cache_hit(cache_type: str = "memory"):
    """Track cache hit."""
    metrics.increment("cache_hits_total", 1, {"type": cache_type})


def track_cache_miss(cache_type: str = "memory"):
    """Track cache miss."""
    metrics.increment("cache_misses_total", 1, {"type": cache_type})


class AlertManager:
    """Simple alert manager for critical events."""
    
    def __init__(self):
        self._handlers: list = []
    
    def register_handler(self, handler: Callable[[str, str, Dict], None]):
        """Register an alert handler."""
        self._handlers.append(handler)
    
    def alert(self, severity: str, message: str, context: Optional[Dict] = None):
        """Send an alert."""
        ctx = context or {}
        logger.error(f"ALERT [{severity}]: {message}", extra=ctx)
        
        for handler in self._handlers:
            try:
                handler(severity, message, ctx)
            except Exception as e:
                logger.error(f"Alert handler failed: {e}")


# Global alert manager
alert_manager = AlertManager()
