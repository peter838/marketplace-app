"""
Application monitoring and alerting system.
Tracks metrics, health checks, and sends alerts when thresholds are exceeded.
"""
import time
import asyncio
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from collections import deque
import functools

from app.core.logging import get_logger

logger = get_logger(__name__)


class AlertSeverity(str, Enum):
    """Alert severity levels."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class MetricPoint:
    """A single metric data point."""
    timestamp: float
    value: float
    labels: Dict[str, str] = field(default_factory=dict)


@dataclass
class Alert:
    """Alert configuration and state."""
    name: str
    severity: AlertSeverity
    condition: Callable[[float], bool]
    message: str
    cooldown_minutes: int = 15
    last_triggered: Optional[datetime] = None
    trigger_count: int = 0


class MetricsCollector:
    """
    Collects and stores application metrics.
    Uses circular buffers to limit memory usage.
    """
    
    def __init__(self, max_points: int = 10000):
        self.max_points = max_points
        self._metrics: Dict[str, deque] = {}
        self._counters: Dict[str, float] = {}
        self._gauges: Dict[str, float] = {}
    
    def record(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Record a metric value."""
        if name not in self._metrics:
            self._metrics[name] = deque(maxlen=self.max_points)
        
        point = MetricPoint(
            timestamp=time.time(),
            value=value,
            labels=labels or {},
        )
        self._metrics[name].append(point)
    
    def increment(self, name: str, value: float = 1.0, labels: Optional[Dict[str, str]] = None):
        """Increment a counter metric."""
        key = f"{name}:{self._labels_key(labels)}"
        self._counters[key] = self._counters.get(key, 0) + value
        self.record(name, self._counters[key], labels)
    
    def gauge(self, name: str, value: float, labels: Optional[Dict[str, str]] = None):
        """Set a gauge metric."""
        key = f"{name}:{self._labels_key(labels)}"
        self._gauges[key] = value
        self.record(name, value, labels)
    
    def _labels_key(self, labels: Optional[Dict[str, str]]) -> str:
        """Convert labels dict to string key."""
        if not labels:
            return ""
        return ",".join(f"{k}={v}" for k, v in sorted(labels.items()))
    
    def get_stats(
        self,
        name: str,
        duration_seconds: int = 300,
    ) -> Optional[Dict[str, Any]]:
        """Get statistics for a metric over a time period."""
        if name not in self._metrics:
            return None
        
        cutoff = time.time() - duration_seconds
        points = [p for p in self._metrics[name] if p.timestamp >= cutoff]
        
        if not points:
            return None
        
        values = [p.value for p in points]
        
        return {
            "count": len(values),
            "min": min(values),
            "max": max(values),
            "avg": sum(values) / len(values),
            "latest": values[-1],
        }
    
    def get_all_metrics(self) -> Dict[str, List[Dict]]:
        """Get all current metrics."""
        result = {}
        for name, points in self._metrics.items():
            result[name] = [
                {
                    "timestamp": p.timestamp,
                    "value": p.value,
                    "labels": p.labels,
                }
                for p in points
            ]
        return result


class AlertManager:
    """
    Manages alerts and notifications.
    Supports multiple notification channels.
    """
    
    def __init__(self):
        self._alerts: Dict[str, Alert] = {}
        self._handlers: List[Callable[[Alert, Dict], None]] = []
        self._notification_history: deque = deque(maxlen=1000)
    
    def register_alert(self, alert: Alert):
        """Register an alert configuration."""
        self._alerts[alert.name] = alert
        logger.info(f"Registered alert: {alert.name}")
    
    def add_handler(self, handler: Callable[[Alert, Dict], None]):
        """Add a notification handler."""
        self._handlers.append(handler)
    
    def check_metric(self, name: str, value: float, context: Optional[Dict] = None):
        """Check all alerts against a metric value."""
        for alert in self._alerts.values():
            if alert.condition(value):
                self._trigger_alert(alert, value, context)
    
    def _trigger_alert(self, alert: Alert, value: float, context: Optional[Dict]):
        """Trigger an alert if not in cooldown."""
        now = datetime.utcnow()
        
        # Check cooldown
        if alert.last_triggered:
            cooldown_end = alert.last_triggered + timedelta(minutes=alert.cooldown_minutes)
            if now < cooldown_end:
                return  # Still in cooldown
        
        # Update alert state
        alert.last_triggered = now
        alert.trigger_count += 1
        
        # Build notification
        notification = {
            "alert_name": alert.name,
            "severity": alert.severity.value,
            "message": alert.message,
            "value": value,
            "timestamp": now.isoformat(),
            "trigger_count": alert.trigger_count,
            "context": context or {},
        }
        
        self._notification_history.append(notification)
        
        # Log based on severity
        log_msg = f"ALERT [{alert.severity.value.upper()}] {alert.name}: {alert.message} (value={value})"
        if alert.severity == AlertSeverity.CRITICAL:
            logger.critical(log_msg, extra=notification)
        elif alert.severity == AlertSeverity.ERROR:
            logger.error(log_msg, extra=notification)
        elif alert.severity == AlertSeverity.WARNING:
            logger.warning(log_msg, extra=notification)
        else:
            logger.info(log_msg, extra=notification)
        
        # Send to handlers
        for handler in self._handlers:
            try:
                handler(alert, notification)
            except Exception as e:
                logger.error(f"Alert handler failed: {e}")
    
    def get_active_alerts(self) -> List[Dict]:
        """Get list of recently triggered alerts."""
        cutoff = datetime.utcnow() - timedelta(hours=24)
        return [
            {
                "name": alert.name,
                "severity": alert.severity.value,
                "last_triggered": alert.last_triggered.isoformat() if alert.last_triggered else None,
                "trigger_count": alert.trigger_count,
            }
            for alert in self._alerts.values()
            if alert.last_triggered and alert.last_triggered > cutoff
        ]


# Global instances
metrics_collector = MetricsCollector()
alert_manager = AlertManager()


def timed(metric_name: str, labels: Optional[Dict[str, str]] = None):
    """Decorator to time function execution and record metric."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start = time.time()
            try:
                return await func(*args, **kwargs)
            finally:
                duration = time.time() - start
                metrics_collector.record(f"{metric_name}_duration_seconds", duration, labels)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start = time.time()
            try:
                return func(*args, **kwargs)
            finally:
                duration = time.time() - start
                metrics_collector.record(f"{metric_name}_duration_seconds", duration, labels)
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator


def count(metric_name: str, labels: Optional[Dict[str, str]] = None):
    """Decorator to count function calls."""
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            metrics_collector.increment(metric_name, 1, labels)
            return await func(*args, **kwargs)
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            metrics_collector.increment(metric_name, 1, labels)
            return func(*args, **kwargs)
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator


def get_metrics_collector() -> MetricsCollector:
    """Get the global metrics collector."""
    return metrics_collector


def get_alert_manager() -> AlertManager:
    """Get the global alert manager."""
    return alert_manager


# Pre-configured alerts for common scenarios
def setup_default_alerts():
    """Set up default monitoring alerts."""
    
    # High error rate alert
    alert_manager.register_alert(Alert(
        name="high_error_rate",
        severity=AlertSeverity.ERROR,
        condition=lambda v: v > 0.05,  # >5% error rate
        message="Error rate exceeded 5%",
        cooldown_minutes=5,
    ))
    
    # High latency alert
    alert_manager.register_alert(Alert(
        name="high_latency",
        severity=AlertSeverity.WARNING,
        condition=lambda v: v > 1.0,  # >1 second p95
        message="P95 latency exceeded 1 second",
        cooldown_minutes=10,
    ))
    
    # Low cache hit rate alert
    alert_manager.register_alert(Alert(
        name="low_cache_hit_rate",
        severity=AlertSeverity.WARNING,
        condition=lambda v: v < 0.5,  # <50% cache hit
        message="Cache hit rate below 50%",
        cooldown_minutes=15,
    ))
    
    # High memory usage alert
    alert_manager.register_alert(Alert(
        name="high_memory_usage",
        severity=AlertSeverity.WARNING,
        condition=lambda v: v > 85,  # >85% memory
        message="Memory usage above 85%",
        cooldown_minutes=5,
    ))
    
    logger.info("Default alerts configured")
