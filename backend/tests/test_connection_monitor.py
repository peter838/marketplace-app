"""Tests for connection pool monitoring."""
import pytest
import asyncio
from datetime import datetime
from unittest.mock import MagicMock, AsyncMock

from app.core.connection_monitor import (
    PoolHealthStatus,
    PoolMetrics,
    ConnectionEvent,
    ConnectionPoolMonitor,
    pool_monitor,
    MonitoredConnection,
)


class TestPoolHealthStatus:
    """Test PoolHealthStatus enum."""
    
    def test_status_values(self):
        """Test health status values."""
        assert PoolHealthStatus.HEALTHY.value == "healthy"
        assert PoolHealthStatus.WARNING.value == "warning"
        assert PoolHealthStatus.CRITICAL.value == "critical"
        assert PoolHealthStatus.UNKNOWN.value == "unknown"


class TestPoolMetrics:
    """Test PoolMetrics dataclass."""
    
    def test_metrics_creation(self):
        """Test creating pool metrics."""
        metrics = PoolMetrics(
            pool_name="test_pool",
            total_connections=10,
            active_connections=5,
            max_connections=20
        )
        
        assert metrics.pool_name == "test_pool"
        assert metrics.total_connections == 10
        assert metrics.active_connections == 5
    
    def test_utilization_percent(self):
        """Test utilization calculation."""
        metrics = PoolMetrics(
            pool_name="test",
            active_connections=15,
            max_connections=20
        )
        
        assert metrics.utilization_percent() == 75.0
    
    def test_utilization_percent_zero_max(self):
        """Test utilization with zero max connections."""
        metrics = PoolMetrics(pool_name="test", max_connections=0)
        assert metrics.utilization_percent() == 0.0
    
    def test_metrics_to_dict(self):
        """Test converting metrics to dictionary."""
        metrics = PoolMetrics(
            pool_name="test_pool",
            active_connections=10,
            max_connections=20,
            status=PoolHealthStatus.HEALTHY
        )
        
        metrics_dict = metrics.to_dict()
        
        assert metrics_dict["pool_name"] == "test_pool"
        assert metrics_dict["utilization_percent"] == 50.0
        assert metrics_dict["status"] == "healthy"


class TestConnectionEvent:
    """Test ConnectionEvent dataclass."""
    
    def test_event_creation(self):
        """Test creating connection event."""
        event = ConnectionEvent(
            event_type="acquire",
            pool_name="test_pool",
            duration_ms=5.5
        )
        
        assert event.event_type == "acquire"
        assert event.pool_name == "test_pool"
        assert event.duration_ms == 5.5


class TestConnectionPoolMonitor:
    """Test ConnectionPoolMonitor class."""
    
    @pytest.fixture
    def monitor(self):
        """Create a test monitor."""
        return ConnectionPoolMonitor(check_interval=1)
    
    def test_register_pool(self, monitor):
        """Test registering a pool."""
        pool = MagicMock()
        monitor.register_pool("test_pool", pool)
        
        assert "test_pool" in monitor._pools
        assert "test_pool" in monitor._metrics
    
    def test_unregister_pool(self, monitor):
        """Test unregistering a pool."""
        pool = MagicMock()
        monitor.register_pool("test_pool", pool)
        monitor.unregister_pool("test_pool")
        
        assert "test_pool" not in monitor._pools
        assert "test_pool" not in monitor._metrics
    
    def test_on_status_change(self, monitor):
        """Test registering status change callback."""
        callback = MagicMock()
        monitor.on_status_change(callback)
        
        assert callback in monitor._callbacks
    
    @pytest.mark.asyncio
    async def test_start_stop(self, monitor):
        """Test starting and stopping monitor."""
        await monitor.start()
        assert monitor._running is True
        assert monitor._task is not None
        
        await monitor.stop()
        assert monitor._running is False
    
    @pytest.mark.asyncio
    async def test_start_already_running(self, monitor):
        """Test starting when already running."""
        await monitor.start()
        first_task = monitor._task
        await monitor.start()  # Should not create duplicate task
        
        assert monitor._task is first_task  # Same task
    
    @pytest.mark.asyncio
    async def test_collect_metrics(self, monitor):
        """Test collecting metrics from pool."""
        pool = MagicMock()
        pool.size = MagicMock(return_value=10)
        pool.max_size = 20
        pool.num_waiting = MagicMock(return_value=2)
        
        monitor.register_pool("test_pool", pool)
        metrics = await monitor._collect_metrics("test_pool", pool)
        
        assert metrics.total_connections == 10
        assert metrics.max_connections == 20
        assert metrics.waiting_requests == 2
    
    @pytest.mark.asyncio
    async def test_collect_metrics_healthy(self, monitor):
        """Test healthy status calculation."""
        pool = MagicMock()
        pool.size = MagicMock(return_value=10)
        pool.max_size = 100
        pool.num_waiting = MagicMock(return_value=0)
        
        monitor.register_pool("test_pool", pool)
        metrics = await monitor._collect_metrics("test_pool", pool)
        
        assert metrics.status == PoolHealthStatus.HEALTHY
    
    @pytest.mark.asyncio
    async def test_collect_metrics_warning(self, monitor):
        """Test warning status calculation."""
        pool = MagicMock()
        pool.size = MagicMock(return_value=75)  # 75% utilization
        pool.max_size = 100
        pool.num_waiting = MagicMock(return_value=6)  # > 5 waiting
        
        monitor.register_pool("test_pool", pool)
        metrics = await monitor._collect_metrics("test_pool", pool)
        
        assert metrics.status == PoolHealthStatus.WARNING
    
    @pytest.mark.asyncio
    async def test_collect_metrics_critical(self, monitor):
        """Test critical status calculation."""
        pool = MagicMock()
        pool.size = MagicMock(return_value=95)  # 95% utilization
        pool.max_size = 100
        pool.num_waiting = MagicMock(return_value=15)  # Many waiting
        
        monitor.register_pool("test_pool", pool)
        metrics = await monitor._collect_metrics("test_pool", pool)
        
        assert metrics.status == PoolHealthStatus.CRITICAL
    
    def test_record_event(self, monitor):
        """Test recording connection event."""
        event = ConnectionEvent(
            event_type="acquire",
            pool_name="test_pool",
            duration_ms=5.0
        )
        
        monitor.record_event(event)
        
        assert event in monitor._events
    
    def test_record_event_trimming(self, monitor):
        """Test that old events are trimmed."""
        monitor._max_events = 5
        
        for i in range(10):
            event = ConnectionEvent(
                event_type="acquire",
                pool_name="test_pool"
            )
            monitor.record_event(event)
        
        assert len(monitor._events) == 5
    
    def test_record_acquire(self, monitor):
        """Test recording connection acquisition."""
        monitor.register_pool("test_pool", MagicMock())
        
        monitor.record_acquire("test_pool", 5.0, success=True)
        
        assert monitor._metrics["test_pool"].total_acquires == 1
        assert monitor._metrics["test_pool"].avg_acquire_time_ms == 5.0
    
    def test_record_acquire_failure(self, monitor):
        """Test recording failed connection acquisition."""
        monitor.register_pool("test_pool", MagicMock())
        
        monitor.record_acquire("test_pool", 10.0, success=False)
        
        assert monitor._metrics["test_pool"].total_acquires == 1
        assert monitor._metrics["test_pool"].failed_acquires == 1
    
    def test_get_metrics_single_pool(self, monitor):
        """Test getting metrics for single pool."""
        monitor.register_pool("test_pool", MagicMock())
        
        metrics = monitor.get_metrics("test_pool")
        
        assert "pool_name" in metrics
        assert metrics["pool_name"] == "test_pool"
    
    def test_get_metrics_all_pools(self, monitor):
        """Test getting metrics for all pools."""
        monitor.register_pool("pool1", MagicMock())
        monitor.register_pool("pool2", MagicMock())
        
        metrics = monitor.get_metrics()
        
        assert "pool1" in metrics
        assert "pool2" in metrics
    
    def test_get_events(self, monitor):
        """Test getting connection events."""
        for i in range(5):
            monitor.record_event(ConnectionEvent(
                event_type="acquire",
                pool_name="test_pool"
            ))
        
        events = monitor.get_events(pool_name="test_pool", limit=3)
        
        assert len(events) == 3
    
    def test_get_events_filtered(self, monitor):
        """Test getting events with filter."""
        monitor.record_event(ConnectionEvent(event_type="acquire", pool_name="pool1"))
        monitor.record_event(ConnectionEvent(event_type="release", pool_name="pool1"))
        monitor.record_event(ConnectionEvent(event_type="acquire", pool_name="pool2"))
        
        events = monitor.get_events(event_type="acquire")
        
        assert len(events) == 2
    
    def test_health_summary_healthy(self, monitor):
        """Test health summary when all pools healthy."""
        monitor.register_pool("pool1", MagicMock())
        monitor._metrics["pool1"].status = PoolHealthStatus.HEALTHY
        monitor.register_pool("pool2", MagicMock())
        monitor._metrics["pool2"].status = PoolHealthStatus.HEALTHY
        
        summary = monitor.get_health_summary()
        
        assert summary["status"] == "healthy"
        assert summary["healthy_pools"] == 2
    
    def test_health_summary_warning(self, monitor):
        """Test health summary with warning."""
        monitor.register_pool("pool1", MagicMock())
        monitor._metrics["pool1"].status = PoolHealthStatus.HEALTHY
        monitor.register_pool("pool2", MagicMock())
        monitor._metrics["pool2"].status = PoolHealthStatus.WARNING
        
        summary = monitor.get_health_summary()
        
        assert summary["status"] == "warning"
        assert summary["warning_pools"] == 1
    
    def test_health_summary_critical(self, monitor):
        """Test health summary with critical."""
        monitor.register_pool("pool1", MagicMock())
        monitor._metrics["pool1"].status = PoolHealthStatus.HEALTHY
        monitor.register_pool("pool2", MagicMock())
        monitor._metrics["pool2"].status = PoolHealthStatus.CRITICAL
        
        summary = monitor.get_health_summary()
        
        assert summary["status"] == "critical"
        assert summary["critical_pools"] == 1
    
    def test_health_summary_no_pools(self, monitor):
        """Test health summary with no pools."""
        summary = monitor.get_health_summary()
        
        assert summary["status"] == "unknown"


class TestMonitoredConnection:
    """Test MonitoredConnection context manager."""
    
    @pytest.mark.asyncio
    async def test_successful_connection(self):
        """Test successful connection acquisition."""
        pool = AsyncMock()
        pool.acquire = AsyncMock(return_value="connection")
        pool.release = AsyncMock()
        
        async with MonitoredConnection("test_pool", pool) as conn:
            assert conn == "connection"
        
        pool.acquire.assert_called_once()
        pool.release.assert_called_once_with("connection")
    
    @pytest.mark.asyncio
    async def test_failed_connection(self):
        """Test failed connection acquisition."""
        pool = AsyncMock()
        pool.acquire = AsyncMock(side_effect=Exception("Connection failed"))
        
        with pytest.raises(Exception, match="Connection failed"):
            async with MonitoredConnection("test_pool", pool) as conn:
                pass
        
        pool.acquire.assert_called_once()


# Global instance test
class TestGlobalPoolMonitor:
    """Test global pool monitor instance."""
    
    def test_pool_monitor_exists(self):
        """Test that global pool_monitor exists."""
        assert pool_monitor is not None
        assert isinstance(pool_monitor, ConnectionPoolMonitor)
