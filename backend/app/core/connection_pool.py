"""
Database Connection Pool Management

Provides efficient database connection pooling with health checks and circuit breaker pattern.
"""
import asyncio
import time
from typing import Optional, Any, Dict
from contextlib import asynccontextmanager
from dataclasses import dataclass
from enum import Enum

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class CircuitState(str, Enum):
    """Circuit breaker states."""
    CLOSED = "closed"      # Normal operation
    OPEN = "open"          # Failing, reject requests
    HALF_OPEN = "half_open"  # Testing if recovered


@dataclass
class PoolStats:
    """Connection pool statistics."""
    total_connections: int = 0
    active_connections: int = 0
    idle_connections: int = 0
    waiting_requests: int = 0
    total_requests: int = 0
    failed_requests: int = 0
    avg_acquire_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "total_connections": self.total_connections,
            "active_connections": self.active_connections,
            "idle_connections": self.idle_connections,
            "waiting_requests": self.waiting_requests,
            "total_requests": self.total_requests,
            "failed_requests": self.failed_requests,
            "avg_acquire_time_ms": round(self.avg_acquire_time_ms, 2),
        }


class CircuitBreaker:
    """
    Circuit breaker pattern for database resilience.
    
    Prevents cascading failures by temporarily rejecting requests
    when the database is experiencing issues.
    """
    
    def __init__(
        self,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 3,
    ):
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls
        
        self._state = CircuitState.CLOSED
        self._failure_count = 0
        self._success_count = 0
        self._last_failure_time: Optional[float] = None
        self._lock = asyncio.Lock()
    
    @property
    def state(self) -> CircuitState:
        return self._state
    
    async def call(self, func, *args, **kwargs):
        """Execute function with circuit breaker protection."""
        async with self._lock:
            if self._state == CircuitState.OPEN:
                if time.time() - self._last_failure_time >= self.recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
                    self._success_count = 0
                    logger.info("Circuit breaker entering half-open state")
                else:
                    raise CircuitBreakerOpen("Circuit breaker is open")
            
            if self._state == CircuitState.HALF_OPEN:
                if self._success_count >= self.half_open_max_calls:
                    raise CircuitBreakerOpen("Circuit breaker half-open limit reached")
        
        try:
            result = await func(*args, **kwargs)
            await self._on_success()
            return result
        except Exception as e:
            await self._on_failure()
            raise
    
    async def _on_success(self):
        """Handle successful call."""
        async with self._lock:
            if self._state == CircuitState.HALF_OPEN:
                self._success_count += 1
                if self._success_count >= self.half_open_max_calls:
                    self._state = CircuitState.CLOSED
                    self._failure_count = 0
                    logger.info("Circuit breaker closed - service recovered")
            else:
                self._failure_count = max(0, self._failure_count - 1)
    
    async def _on_failure(self):
        """Handle failed call."""
        async with self._lock:
            self._failure_count += 1
            self._last_failure_time = time.time()
            
            if self._state == CircuitState.HALF_OPEN:
                self._state = CircuitState.OPEN
                logger.warning("Circuit breaker opened - failure in half-open state")
            elif self._failure_count >= self.failure_threshold:
                self._state = CircuitState.OPEN
                logger.warning(
                    "Circuit breaker opened",
                    failure_count=self._failure_count,
                )


class CircuitBreakerOpen(Exception):
    """Exception raised when circuit breaker is open."""
    pass


class DatabasePool:
    """
    Database connection pool with health checks and circuit breaker.
    
    Features:
    - Connection pooling with min/max limits
    - Health checks for connections
    - Circuit breaker for resilience
    - Statistics tracking
    - Automatic reconnection
    """
    
    def __init__(
        self,
        min_connections: int = 5,
        max_connections: int = 20,
        max_idle_time: float = 300.0,  # 5 minutes
        health_check_interval: float = 30.0,
    ):
        self.min_connections = min_connections
        self.max_connections = max_connections
        self.max_idle_time = max_idle_time
        self.health_check_interval = health_check_interval
        
        self._pool: Optional[Any] = None
        self._circuit_breaker = CircuitBreaker()
        self._stats = PoolStats()
        self._stats_lock = asyncio.Lock()
        self._health_check_task: Optional[asyncio.Task] = None
        self._shutdown = False
    
    async def initialize(self, connection_string: str) -> None:
        """Initialize the connection pool."""
        try:
            # This would use asyncpg or similar for real implementation
            # For now, we mock the pool interface
            logger.info(
                "Initializing database pool",
                min_connections=self.min_connections,
                max_connections=self.max_connections,
            )
            self._pool = MockPool(
                min_connections=self.min_connections,
                max_connections=self.max_connections,
            )
            
            # Start health check task
            self._health_check_task = asyncio.create_task(
                self._health_check_loop()
            )
            
        except Exception as e:
            logger.error("Failed to initialize database pool", error=str(e))
            raise
    
    async def shutdown(self) -> None:
        """Shutdown the connection pool."""
        self._shutdown = True
        
        if self._health_check_task:
            self._health_check_task.cancel()
            try:
                await self._health_check_task
            except asyncio.CancelledError:
                pass
        
        if self._pool:
            await self._pool.close()
            logger.info("Database pool shut down")
    
    @asynccontextmanager
    async def acquire(self, timeout: float = 30.0):
        """
        Acquire a connection from the pool.
        
        Usage:
            async with pool.acquire() as conn:
                await conn.execute("SELECT 1")
        """
        start_time = time.time()
        
        try:
            # Check circuit breaker
            conn = await self._circuit_breaker.call(
                self._acquire_connection,
                timeout,
            )
            
            # Update stats
            async with self._stats_lock:
                self._stats.active_connections += 1
                self._stats.total_requests += 1
                acquire_time = (time.time() - start_time) * 1000
                self._stats.avg_acquire_time_ms = (
                    (self._stats.avg_acquire_time_ms * (self._stats.total_requests - 1) + acquire_time)
                    / self._stats.total_requests
                )
            
            try:
                yield conn
            finally:
                async with self._stats_lock:
                    self._stats.active_connections -= 1
                await self._release_connection(conn)
                
        except CircuitBreakerOpen:
            async with self._stats_lock:
                self._stats.failed_requests += 1
            raise
        except Exception as e:
            async with self._stats_lock:
                self._stats.failed_requests += 1
            logger.error("Failed to acquire connection", error=str(e))
            raise
    
    async def _acquire_connection(self, timeout: float) -> Any:
        """Acquire a connection from the underlying pool."""
        if not self._pool:
            raise RuntimeError("Pool not initialized")
        return await self._pool.acquire(timeout=timeout)
    
    async def _release_connection(self, conn: Any) -> None:
        """Release a connection back to the pool."""
        if self._pool:
            await self._pool.release(conn)
    
    async def _health_check_loop(self) -> None:
        """Background task for health checks."""
        while not self._shutdown:
            try:
                await asyncio.sleep(self.health_check_interval)
                await self._perform_health_check()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Health check error", error=str(e))
    
    async def _perform_health_check(self) -> None:
        """Perform health check on pool connections."""
        if not self._pool:
            return
        
        try:
            # Check if we can acquire and use a connection
            async with self.acquire(timeout=5.0) as conn:
                await conn.execute("SELECT 1")
            
            logger.debug("Health check passed")
        except Exception as e:
            logger.warning("Health check failed", error=str(e))
    
    def get_stats(self) -> PoolStats:
        """Get current pool statistics."""
        return self._stats
    
    @property
    def circuit_state(self) -> CircuitState:
        """Get circuit breaker state."""
        return self._circuit_breaker.state


class MockPool:
    """Mock pool for demonstration (replace with asyncpg in production)."""
    
    def __init__(self, min_connections: int, max_connections: int):
        self.min_connections = min_connections
        self.max_connections = max_connections
        self._connections: list = []
        self._lock = asyncio.Lock()
    
    async def acquire(self, timeout: float = 30.0):
        """Acquire a connection."""
        async with self._lock:
            if len(self._connections) < self.max_connections:
                conn = MockConnection()
                self._connections.append(conn)
                return conn
            else:
                raise RuntimeError("Pool exhausted")
    
    async def release(self, conn: Any) -> None:
        """Release a connection."""
        # In real implementation, return to pool
        pass
    
    async def close(self) -> None:
        """Close all connections."""
        self._connections.clear()


class MockConnection:
    """Mock connection for demonstration."""
    
    async def execute(self, query: str, *args) -> Any:
        """Execute a query."""
        # Mock implementation
        return None
    
    async def fetch(self, query: str, *args) -> list:
        """Fetch results."""
        return []


# Global pool instance
db_pool: Optional[DatabasePool] = None


async def init_pool() -> DatabasePool:
    """Initialize the global database pool."""
    global db_pool
    db_pool = DatabasePool()
    # In production, pass actual connection string
    await db_pool.initialize("postgresql://...")
    return db_pool


async def close_pool() -> None:
    """Close the global database pool."""
    global db_pool
    if db_pool:
        await db_pool.shutdown()
        db_pool = None
