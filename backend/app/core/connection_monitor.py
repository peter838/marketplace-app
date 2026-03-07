"""
Database Connection Pool Monitoring

Tracks connection pool health and performance metrics.
"""
import time
import asyncio
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class PoolHealthStatus(Enum):
    """Connection pool health status."""
    HEALTHY = "healthy"
    WARNING = "warning"
    CRITICAL = "critical"
    UNKNOWN = "unknown"


@dataclass
class PoolMetrics:
    """Connection pool metrics."""
    pool_name: str
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    max_connections: int = 0
    
    # Timing metrics
    avg_acquire_time_ms: float = 0.0
    max_acquire_time_ms: float = 0.0
    total_acquires: int = 0
    failed_acquires: int = 0
    
    # Health
    status: PoolHealthStatus = PoolHealthStatus.UNKNOWN
    last_check: datetime = field(default_factory=datetime.utcnow)
    
    def utilization_percent(self) -> float:
        """Calculate pool utilization percentage."""
        if self.max_connections == 0:
            return 0.0
        return (self.active_connections / self.max_connections) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "pool_name": self.pool_name,
            "total_connections": self.total_connections,
            "active_connections": self.active_connections,
            "idle_connections": self.idle_connections,
            "waiting_requests": self.waiting_requests,
            "max_connections": self.max_connections,
            "utilization_percent": round(self.utilization_percent(), 2),
            "avg_acquire_time_ms": round(self.avg_acquire_time_ms, 2),
            "max_acquire_time_ms": round(self.max_acquire_time_ms, 2),
            "total_acquires": self.total_acquires,
            "failed_acquires": self.failed_acquires,
            "status": self.status.value,
            "last_check": self.last_check.isoformat(),
        }


@dataclass
class ConnectionEvent:
    """Represents a connection lifecycle event."""
    event_type: str  # acquire, release, create, close, error
    pool_name: str
    connection_id: Optional[str] = None
    timestamp: datetime = field(default_factory=datetime.utcnow)
    duration_ms: Optional[float] = None
    error: Optional[str] = None


class ConnectionPoolMonitor:
    """Monitor for database connection pools."""
    
    def __init__(self, check_interval: int = 30):
        self.check_interval = check_interval
        self._pools: Dict[str, Any] = {}
        self._metrics: Dict[str, PoolMetrics] = {}
        self._events: List[ConnectionEvent] = []
        self._max_events = 1000
        self._running = False
        self._task: Optional[asyncio.Task] = None
        self._callbacks: List[Callable[[str, PoolMetrics], None]] = []
        self._lock = asyncio.Lock()
    
    def register_pool(self, name: str, pool: Any) -> None:
        """Register a connection pool for monitoring."""
        self._pools[name] = pool
        self._metrics[name] = PoolMetrics(pool_name=name)
        logger.info(f"Registered pool for monitoring: {name}")
    
    def unregister_pool(self, name: str) -> None:
        """Unregister a connection pool."""
        if name in self._pools:
            del self._pools[name]
        if name in self._metrics:
            del self._metrics[name]
        logger.info(f"Unregistered pool: {name}")
    
    def on_status_change(self, callback: Callable[[str, PoolMetrics], None]) -> None:
        """Register a callback for status changes."""
        self._callbacks.append(callback)
    
    async def start(self) -> None:
        """Start the monitoring loop."""
        if self._running:
            return
        
        self._running = True
        self._task = asyncio.create_task(self._monitor_loop())
        logger.info("Connection pool monitor started")
    
    async def stop(self) -> None:
        """Stop the monitoring loop."""
        self._running = False
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
        logger.info("Connection pool monitor stopped")
    
    async def _monitor_loop(self) -> None:
        """Main monitoring loop."""
        while self._running:
            try:
                await self._check_all_pools()
                await asyncio.sleep(self.check_interval)
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Monitor loop error: {e}")
                await asyncio.sleep(self.check_interval)
    
    async def _check_all_pools(self) -> None:
        """Check all registered pools."""
        for name, pool in self._pools.items():
            try:
                metrics = await self._collect_metrics(name, pool)
                
                async with self._lock:
                    old_metrics = self._metrics.get(name)
                    self._metrics[name] = metrics
                    
                    # Check for status changes
                    if old_metrics and old_metrics.status != metrics.status:
                        await self._notify_status_change(name, metrics)
                        
            except Exception as e:
                logger.error(f"Error checking pool {name}: {e}")
    
    async def _collect_metrics(self, name: str, pool: Any) -> PoolMetrics:
        """Collect metrics from a pool."""
        metrics = PoolMetrics(pool_name=name)
        
        # Try to extract metrics from common pool implementations
        if hasattr(pool, 'size'):
            metrics.total_connections = pool.size()
        if hasattr(pool, 'max_size'):
            metrics.max_connections = pool.max_size
        if hasattr(pool, 'num_waiting'):
            metrics.waiting_requests = pool.num_waiting()
        
        # Calculate health status
        if metrics.max_connections > 0:
            utilization = metrics.utilization_percent()
            
            if utilization >= 90 or metrics.waiting_requests > 10:
                metrics.status = PoolHealthStatus.CRITICAL
            elif utilization >= 75 or metrics.waiting_requests > 5:
                metrics.status = PoolHealthStatus.WARNING
            else:
                metrics.status = PoolHealthStatus.HEALTHY
        
        metrics.last_check = datetime.utcnow()
        return metrics
    
    async def _notify_status_change(self, name: str, metrics: PoolMetrics) -> None:
        """Notify callbacks of status change."""
        for callback in self._callbacks:
            try:
                callback(name, metrics)
            except Exception as e:
                logger.error(f"Status change callback error: {e}")
    
    def record_event(self, event: ConnectionEvent) -> None:
        """Record a connection event."""
        self._events.append(event)
        
        # Trim old events
        if len(self._events) > self._max_events:
            self._events = self._events[-self._max_events:]
    
    def record_acquire(self, pool_name: str, duration_ms: float, success: bool = True) -> None:
        """Record a connection acquisition."""
        event = ConnectionEvent(
            event_type="acquire",
            pool_name=pool_name,
            duration_ms=duration_ms
        )
        if not success:
            event.error = "Failed to acquire connection"
        self.record_event(event)
        
        # Update metrics
        if pool_name in self._metrics:
            metrics = self._metrics[pool_name]
            metrics.total_acquires += 1
            if not success:
                metrics.failed_acquires += 1
            # Update running average
            metrics.avg_acquire_time_ms = (
                (metrics.avg_acquire_time_ms * (metrics.total_acquires - 1) + duration_ms)
                / metrics.total_acquires
            )
            metrics.max_acquire_time_ms = max(metrics.max_acquire_time_ms, duration_ms)
    
    def get_metrics(self, pool_name: Optional[str] = None) -> Dict[str, Any]:
        """Get metrics for all pools or a specific pool."""
        if pool_name:
            metrics = self._metrics.get(pool_name)
            return metrics.to_dict() if metrics else {}
        
        return {
            name: metrics.to_dict()
            for name, metrics in self._metrics.items()
        }
    
    def get_events(
        self,
        pool_name: Optional[str] = None,
        event_type: Optional[str] = None,
        limit: int = 100
    ) -> List[Dict[str, Any]]:
        """Get recent connection events."""
        events = self._events
        
        if pool_name:
            events = [e for e in events if e.pool_name == pool_name]
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        
        events = sorted(events, key=lambda e: e.timestamp, reverse=True)
        
        return [
            {
                "event_type": e.event_type,
                "pool_name": e.pool_name,
                "connection_id": e.connection_id,
                "timestamp": e.timestamp.isoformat(),
                "duration_ms": e.duration_ms,
                "error": e.error,
            }
            for e in events[:limit]
        ]
    
    def get_health_summary(self) -> Dict[str, Any]:
        """Get overall health summary."""
        if not self._metrics:
            return {"status": PoolHealthStatus.UNKNOWN.value, "pools": {}}
        
        statuses = [m.status for m in self._metrics.values()]
        
        if any(s == PoolHealthStatus.CRITICAL for s in statuses):
            overall = PoolHealthStatus.CRITICAL
        elif any(s == PoolHealthStatus.WARNING for s in statuses):
            overall = PoolHealthStatus.WARNING
        elif all(s == PoolHealthStatus.HEALTHY for s in statuses):
            overall = PoolHealthStatus.HEALTHY
        else:
            overall = PoolHealthStatus.UNKNOWN
        
        return {
            "status": overall.value,
            "total_pools": len(self._metrics),
            "healthy_pools": sum(1 for s in statuses if s == PoolHealthStatus.HEALTHY),
            "warning_pools": sum(1 for s in statuses if s == PoolHealthStatus.WARNING),
            "critical_pools": sum(1 for s in statuses if s == PoolHealthStatus.CRITICAL),
            "pools": self.get_metrics(),
        }


# Global monitor instance
pool_monitor = ConnectionPoolMonitor()


# Context manager for tracking connection acquisition
class MonitoredConnection:
    """Context manager that monitors connection acquisition."""
    
    def __init__(self, pool_name: str, pool: Any):
        self.pool_name = pool_name
        self.pool = pool
        self.connection = None
        self.start_time = None
    
    async def __aenter__(self):
        self.start_time = time.time()
        try:
            # This would integrate with actual pool
            self.connection = await self.pool.acquire()
            duration_ms = (time.time() - self.start_time) * 1000
            pool_monitor.record_acquire(self.pool_name, duration_ms, success=True)
            return self.connection
        except Exception as e:
            duration_ms = (time.time() - self.start_time) * 1000
            pool_monitor.record_acquire(self.pool_name, duration_ms, success=False)
            raise
    
    async def __aexit__(self, exc_type, exc_val, exc_tb):
        if self.connection:
            await self.pool.release(self.connection)
