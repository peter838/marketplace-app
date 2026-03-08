"""
Database Connection Pool Metrics and Optimization

Provides monitoring and metrics for database connection pools.
"""
import time
from dataclasses import dataclass, field
from typing import Dict, Any, Optional
from contextlib import asynccontextmanager

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class PoolMetrics:
    """Database connection pool metrics."""
    pool_name: str
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    
    # Timing metrics
    total_acquisitions: int = 0
    total_releases: int = 0
    total_wait_time: float = 0.0
    total_use_time: float = 0.0
    
    # Error metrics
    timeout_errors: int = 0
    connection_errors: int = 0
    
    # Timestamps
    last_acquisition: Optional[float] = None
    last_release: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary."""
        avg_wait = (self.total_wait_time / max(self.total_acquisitions, 1))
        avg_use = (self.total_use_time / max(self.total_releases, 1))
        
        return {
            "pool_name": self.pool_name,
            "connections": {
                "total": self.total_connections,
                "active": self.active_connections,
                "idle": self.idle_connections,
                "utilization": round(self.active_connections / max(self.total_connections, 1) * 100, 2),
            },
            "waiting_requests": self.waiting_requests,
            "operations": {
                "acquisitions": self.total_acquisitions,
                "releases": self.total_releases,
            },
            "timing": {
                "avg_wait_ms": round(avg_wait * 1000, 2),
                "avg_use_ms": round(avg_use * 1000, 2),
                "last_acquisition": self.last_acquisition,
                "last_release": self.last_release,
            },
            "errors": {
                "timeouts": self.timeout_errors,
                "connection_failures": self.connection_errors,
            },
        }


class ConnectionPoolMonitor:
    """
    Monitor for database connection pools.
    
    Tracks connection usage, wait times, and errors.
    """
    
    def __init__(self):
        self._pools: Dict[str, PoolMetrics] = {}
    
    def register_pool(self, name: str) -> PoolMetrics:
        """Register a new pool for monitoring."""
        if name not in self._pools:
            self._pools[name] = PoolMetrics(pool_name=name)
        return self._pools[name]
    
    def get_metrics(self, name: str) -> Optional[PoolMetrics]:
        """Get metrics for a specific pool."""
        return self._pools.get(name)
    
    def get_all_metrics(self) -> Dict[str, Dict[str, Any]]:
        """Get metrics for all pools."""
        return {name: metrics.to_dict() for name, metrics in self._pools.items()}
    
    def record_acquisition(self, pool_name: str, wait_time: float):
        """Record a connection acquisition."""
        metrics = self._pools.get(pool_name)
        if metrics:
            metrics.total_acquisitions += 1
            metrics.total_wait_time += wait_time
            metrics.last_acquisition = time.time()
            metrics.active_connections += 1
            metrics.idle_connections = max(0, metrics.idle_connections - 1)
    
    def record_release(self, pool_name: str, use_time: float):
        """Record a connection release."""
        metrics = self._pools.get(pool_name)
        if metrics:
            metrics.total_releases += 1
            metrics.total_use_time += use_time
            metrics.last_release = time.time()
            metrics.active_connections = max(0, metrics.active_connections - 1)
            metrics.idle_connections += 1
    
    def record_timeout(self, pool_name: str):
        """Record a connection timeout."""
        metrics = self._pools.get(pool_name)
        if metrics:
            metrics.timeout_errors += 1
    
    def record_connection_error(self, pool_name: str):
        """Record a connection error."""
        metrics = self._pools.get(pool_name)
        if metrics:
            metrics.connection_errors += 1
    
    def update_pool_size(self, pool_name: str, total: int, active: int, idle: int):
        """Update pool size metrics."""
        metrics = self._pools.get(pool_name)
        if metrics:
            metrics.total_connections = total
            metrics.active_connections = active
            metrics.idle_connections = idle


# Global pool monitor
pool_monitor = ConnectionPoolMonitor()


@asynccontextmanager
async def monitored_connection(pool_name: str, connection_func):
    """
    Context manager for monitored database connections.
    
    Usage:
        async with monitored_connection("main", get_db_conn) as conn:
            await conn.execute("SELECT 1")
    """
    start_wait = time.time()
    conn = None
    
    try:
        conn = await connection_func()
        wait_time = time.time() - start_wait
        pool_monitor.record_acquisition(pool_name, wait_time)
        
        start_use = time.time()
        yield conn
        use_time = time.time() - start_use
        pool_monitor.record_release(pool_name, use_time)
        
    except TimeoutError:
        pool_monitor.record_timeout(pool_name)
        raise
    except Exception as e:
        pool_monitor.record_connection_error(pool_name)
        raise
    finally:
        if conn:
            try:
                await conn.close()
            except Exception:
                pass
