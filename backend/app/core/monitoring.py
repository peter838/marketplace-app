"""
Monitoring and metrics collection with Prometheus support.
Provides request metrics, business metrics, and health monitoring.
"""
import time
from typing import Dict, Any, Optional, Callable
from dataclasses import dataclass, field
from collections import defaultdict
import asyncio
from functools import wraps

# Try to import prometheus client
try:
    from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest, CONTENT_TYPE_LATEST
    PROMETHEUS_AVAILABLE = True
except ImportError:
    PROMETHEUS_AVAILABLE = False

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


# Metric definitions (only if prometheus available)
if PROMETHEUS_AVAILABLE:
    # Request metrics
    REQUEST_COUNT = Counter(
        'marketplace_requests_total',
        'Total requests',
        ['method', 'endpoint', 'status_code']
    )
    
    REQUEST_LATENCY = Histogram(
        'marketplace_request_latency_seconds',
        'Request latency in seconds',
        ['method', 'endpoint'],
        buckets=[0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
    )
    
    # Business metrics
    APPS_INSTALLED = Counter(
        'marketplace_apps_installed_total',
        'Total app installations',
        ['app_id', 'app_name']
    )
    
    APPS_VIEWED = Counter(
        'marketplace_apps_viewed_total',
        'Total app views',
        ['app_id', 'app_name']
    )
    
    # Cache metrics
    CACHE_HITS = Counter(
        'marketplace_cache_hits_total',
        'Total cache hits',
        ['cache_name']
    )
    
    CACHE_MISSES = Counter(
        'marketplace_cache_misses_total',
        'Total cache misses',
        ['cache_name']
    )
    
    CACHE_SIZE = Gauge(
        'marketplace_cache_size',
        'Current cache size',
        ['cache_name']
    )
    
    # Rate limiting metrics
    RATE_LIMIT_HITS = Counter(
        'marketplace_rate_limit_hits_total',
        'Total rate limit hits',
        ['endpoint', 'client_ip']
    )
    
    # Database metrics
    DB_QUERY_LATENCY = Histogram(
        'marketplace_db_query_latency_seconds',
        'Database query latency',
        ['operation', 'table'],
        buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
    )
    
    DB_CONNECTIONS = Gauge(
        'marketplace_db_connections',
        'Current database connections',
        ['state']
    )
    
    # Application info
    APP_INFO = Info('marketplace_app', 'Application information')
    APP_INFO.info({
        'version': settings.VERSION,
        'environment': settings.ENVIRONMENT,
    })
else:
    # Mock metrics for when prometheus is not available
    class MockMetric:
        def labels(self, *args, **kwargs):
            return self
        def inc(self, *args, **kwargs):
            pass
        def observe(self, *args, **kwargs):
            pass
        def set(self, *args, **kwargs):
            pass
    
    REQUEST_COUNT = MockMetric()
    REQUEST_LATENCY = MockMetric()
    APPS_INSTALLED = MockMetric()
    APPS_VIEWED = MockMetric()
    CACHE_HITS = MockMetric()
    CACHE_MISSES = MockMetric()
    CACHE_SIZE = MockMetric()
    RATE_LIMIT_HITS = MockMetric()
    DB_QUERY_LATENCY = MockMetric()
    DB_CONNECTIONS = MockMetric()


class MetricsCollector:
    """Collects and exposes application metrics."""
    
    def __init__(self):
        self._custom_metrics: Dict[str, Any] = {}
        self._counters: Dict[str, int] = defaultdict(int)
        self._gauges: Dict[str, float] = {}
        self._histograms: Dict[str, list] = defaultdict(list)
    
    def record_request(
        self,
        method: str,
        endpoint: str,
        status_code: int,
        latency_seconds: float
    ):
        """Record HTTP request metrics."""
        REQUEST_COUNT.labels(
            method=method,
            endpoint=endpoint,
            status_code=str(status_code)
        ).inc()
        
        REQUEST_LATENCY.labels(
            method=method,
            endpoint=endpoint
        ).observe(latency_seconds)
    
    def record_app_install(self, app_id: str, app_name: str):
        """Record app installation."""
        APPS_INSTALLED.labels(app_id=app_id, app_name=app_name).inc()
        self._counters[f'installs:{app_id}'] += 1
    
    def record_app_view(self, app_id: str, app_name: str):
        """Record app view."""
        APPS_VIEWED.labels(app_id=app_id, app_name=app_name).inc()
        self._counters[f'views:{app_id}'] += 1
    
    def record_cache_hit(self, cache_name: str = 'default'):
        """Record cache hit."""
        CACHE_HITS.labels(cache_name=cache_name).inc()
    
    def record_cache_miss(self, cache_name: str = 'default'):
        """Record cache miss."""
        CACHE_MISSES.labels(cache_name=cache_name).inc()
    
    def set_cache_size(self, size: int, cache_name: str = 'default'):
        """Set current cache size."""
        CACHE_SIZE.labels(cache_name=cache_name).set(size)
    
    def record_rate_limit_hit(self, endpoint: str, client_ip: str):
        """Record rate limit hit."""
        RATE_LIMIT_HITS.labels(endpoint=endpoint, client_ip=client_ip).inc()
    
    def record_db_query(self, operation: str, table: str, latency_seconds: float):
        """Record database query latency."""
        DB_QUERY_LATENCY.labels(operation=operation, table=table).observe(latency_seconds)
    
    def set_db_connections(self, active: int, idle: int):
        """Set database connection counts."""
        DB_CONNECTIONS.labels(state='active').set(active)
        DB_CONNECTIONS.labels(state='idle').set(idle)
    
    def increment(self, name: str, value: int = 1, labels: Optional[Dict] = None):
        """Increment a custom counter."""
        key = f"{name}:{str(labels)}" if labels else name
        self._counters[key] += value
    
    def gauge(self, name: str, value: float, labels: Optional[Dict] = None):
        """Set a custom gauge."""
        key = f"{name}:{str(labels)}" if labels else name
        self._gauges[key] = value
    
    def histogram(self, name: str, value: float, labels: Optional[Dict] = None):
        """Record a value to a custom histogram."""
        key = f"{name}:{str(labels)}" if labels else name
        self._histograms[key].append(value)
    
    def time_operation(self, name: str):
        """Context manager to time an operation."""
        return TimedOperation(self, name)
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get all collected metrics."""
        return {
            'counters': dict(self._counters),
            'gauges': self._gauges,
            'histograms': {k: {
                'count': len(v),
                'sum': sum(v),
                'avg': sum(v) / len(v) if v else 0,
                'min': min(v) if v else 0,
                'max': max(v) if v else 0,
            } for k, v in self._histograms.items()},
        }


class TimedOperation:
    """Context manager for timing operations."""
    
    def __init__(self, collector: MetricsCollector, name: str):
        self.collector = collector
        self.name = name
        self.start_time: Optional[float] = None
    
    def __enter__(self):
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if self.start_time is not None:
            duration = time.time() - self.start_time
            self.collector.histogram(f'{self.name}_duration_seconds', duration)


# Global metrics collector
metrics_collector = MetricsCollector()


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector."""
    return metrics_collector


def timed(metric_name: str):
    """Decorator to time a function."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.time() - start
                metrics_collector.histogram(metric_name, duration)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                duration = time.time() - start
                metrics_collector.histogram(metric_name, duration)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


def count_calls(metric_name: str):
    """Decorator to count function calls."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            metrics_collector.increment(metric_name)
            return await func(*args, **kwargs)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            metrics_collector.increment(metric_name)
            return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


async def generate_prometheus_metrics() -> str:
    """Generate Prometheus-formatted metrics."""
    if PROMETHEUS_AVAILABLE:
        return generate_latest().decode('utf-8')
    
    # Fallback: generate simple text format
    lines = [
        "# HELP marketplace_info Application information",
        "# TYPE marketplace_info gauge",
        f'marketplace_info{{version="{settings.VERSION}",environment="{settings.ENVIRONMENT}"}} 1',
        "",
        "# HELP marketplace_requests_total Total requests",
        "# TYPE marketplace_requests_total counter",
    ]
    
    # Add custom metrics
    for name, value in metrics_collector._counters.items():
        lines.append(f'marketplace_custom_counter{{name="{name}"}} {value}')
    
    for name, value in metrics_collector._gauges.items():
        lines.append(f'marketplace_custom_gauge{{name="{name}"}} {value}')
    
    return "\n".join(lines)


class PerformanceProfiler:
    """Simple performance profiler for development."""
    
    def __init__(self):
        self.profiles: Dict[str, list] = defaultdict(list)
        self.active_profiles: Dict[str, float] = {}
    
    def start(self, name: str):
        """Start profiling a section."""
        self.active_profiles[name] = time.time()
    
    def end(self, name: str):
        """End profiling a section."""
        if name in self.active_profiles:
            duration = time.time() - self.active_profiles[name]
            self.profiles[name].append(duration)
            del self.active_profiles[name]
            return duration
        return None
    
    def get_summary(self) -> Dict[str, Dict[str, float]]:
        """Get profiling summary."""
        summary = {}
        for name, times in self.profiles.items():
            if times:
                summary[name] = {
                    'count': len(times),
                    'total': sum(times),
                    'mean': sum(times) / len(times),
                    'min': min(times),
                    'max': max(times),
                }
        return summary
    
    def reset(self):
        """Reset all profiles."""
        self.profiles.clear()
        self.active_profiles.clear()


# Global profiler
profiler = PerformanceProfiler()


def profile(name: str):
    """Decorator to profile a function."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            profiler.start(name)
            try:
                return await func(*args, **kwargs)
            finally:
                profiler.end(name)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            profiler.start(name)
            try:
                return func(*args, **kwargs)
            finally:
                profiler.end(name)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator
