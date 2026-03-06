"""
Database Connection Pool Manager
Provides connection pooling, retry logic, and query optimization
"""
import asyncio
import time
from contextlib import asynccontextmanager
from typing import Any, AsyncGenerator, Dict, List, Optional, TypeVar
from functools import wraps

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar('T')

class ConnectionPoolMetrics:
    """Metrics for connection pool monitoring"""
    
    def __init__(self):
        self.total_connections = 0
        self.active_connections = 0
        self.idle_connections = 0
        self.waiting_requests = 0
        self.total_queries = 0
        self.failed_queries = 0
        self.slow_queries = 0
        self.query_times: List[float] = []
        
    def record_query(self, duration_ms: float, failed: bool = False):
        """Record query execution metrics"""
        self.total_queries += 1
        if failed:
            self.failed_queries += 1
        if duration_ms > 1000:  # Queries slower than 1 second
            self.slow_queries += 1
        self.query_times.append(duration_ms)
        # Keep only last 1000 query times
        if len(self.query_times) > 1000:
            self.query_times.pop(0)
    
    @property
    def avg_query_time_ms(self) -> float:
        """Average query execution time"""
        if not self.query_times:
            return 0.0
        return sum(self.query_times) / len(self.query_times)
    
    @property
    def p95_query_time_ms(self) -> float:
        """95th percentile query time"""
        if not self.query_times:
            return 0.0
        sorted_times = sorted(self.query_times)
        idx = int(len(sorted_times) * 0.95)
        return sorted_times[idx]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert metrics to dictionary"""
        return {
            "total_connections": self.total_connections,
            "active_connections": self.active_connections,
            "idle_connections": self.idle_connections,
            "waiting_requests": self.waiting_requests,
            "total_queries": self.total_queries,
            "failed_queries": self.failed_queries,
            "slow_queries": self.slow_queries,
            "avg_query_time_ms": round(self.avg_query_time_ms, 2),
            "p95_query_time_ms": round(self.p95_query_time_ms, 2),
        }


class QueryRetryConfig:
    """Configuration for query retry logic"""
    
    def __init__(
        self,
        max_retries: int = 3,
        base_delay: float = 0.1,
        max_delay: float = 2.0,
        exponential_base: float = 2.0,
        retryable_errors: Optional[List[str]] = None
    ):
        self.max_retries = max_retries
        self.base_delay = base_delay
        self.max_delay = max_delay
        self.exponential_base = exponential_base
        self.retryable_errors = retryable_errors or [
            "connection reset",
            "connection refused",
            "timeout",
            "deadlock",
            "lock wait timeout",
        ]


def with_retry(config: Optional[QueryRetryConfig] = None):
    """Decorator for adding retry logic to database operations"""
    retry_config = config or QueryRetryConfig()
    
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            last_exception = None
            
            for attempt in range(retry_config.max_retries + 1):
                try:
                    return await func(*args, **kwargs)
                except Exception as e:
                    last_exception = e
                    error_str = str(e).lower()
                    
                    # Check if error is retryable
                    is_retryable = any(
                        err in error_str 
                        for err in retry_config.retryable_errors
                    )
                    
                    if not is_retryable or attempt == retry_config.max_retries:
                        raise
                    
                    # Calculate delay with exponential backoff
                    delay = min(
                        retry_config.base_delay * (retry_config.exponential_base ** attempt),
                        retry_config.max_delay
                    )
                    
                    logger.warning(
                        f"Database operation failed (attempt {attempt + 1}/{retry_config.max_retries + 1}), "
                        f"retrying in {delay:.2f}s",
                        error=str(e),
                        function=func.__name__
                    )
                    
                    await asyncio.sleep(delay)
            
            raise last_exception
        
        return wrapper
    return decorator


class ConnectionPool:
    """
    Connection pool manager for Supabase/postgrest
    Provides connection reuse, metrics, and health monitoring
    """
    
    def __init__(
        self,
        max_connections: int = 20,
        min_connections: int = 5,
        max_idle_time: float = 300.0,  # 5 minutes
        max_lifetime: float = 3600.0,   # 1 hour
    ):
        self.max_connections = max_connections
        self.min_connections = min_connections
        self.max_idle_time = max_idle_time
        self.max_lifetime = max_lifetime
        
        self._pool: asyncio.Queue = asyncio.Queue(maxsize=max_connections)
        self._semaphore = asyncio.Semaphore(max_connections)
        self._metrics = ConnectionPoolMetrics()
        self._closed = False
        self._cleanup_task: Optional[asyncio.Task] = None
        
    async def initialize(self):
        """Initialize the connection pool"""
        logger.info(
            "Initializing connection pool",
            min_connections=self.min_connections,
            max_connections=self.max_connections
        )
        
        # Pre-create minimum connections
        for _ in range(self.min_connections):
            conn = await self._create_connection()
            await self._pool.put(conn)
        
        # Start cleanup task
        self._cleanup_task = asyncio.create_task(self._cleanup_loop())
        
    async def _create_connection(self) -> Dict[str, Any]:
        """Create a new database connection"""
        from supabase import create_client
        
        client = create_client(
            settings.SUPABASE_URL,
            settings.SUPABASE_SERVICE_KEY or settings.SUPABASE_KEY
        )
        
        conn = {
            "client": client,
            "created_at": time.time(),
            "last_used": time.time(),
            "use_count": 0,
        }
        
        self._metrics.total_connections += 1
        return conn
    
    async def _cleanup_loop(self):
        """Background task to clean up idle connections"""
        while not self._closed:
            try:
                await asyncio.sleep(60)  # Check every minute
                await self._cleanup_idle_connections()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in cleanup loop", error=str(e))
    
    async def _cleanup_idle_connections(self):
        """Remove idle connections that have exceeded max_idle_time"""
        now = time.time()
        to_remove = []
        
        # Temporarily drain the pool to check connections
        temp_connections = []
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                idle_time = now - conn["last_used"]
                lifetime = now - conn["created_at"]
                
                # Remove if idle too long or exceeded max lifetime
                if idle_time > self.max_idle_time or lifetime > self.max_lifetime:
                    to_remove.append(conn)
                else:
                    temp_connections.append(conn)
            except asyncio.QueueEmpty:
                break
        
        # Put back valid connections
        for conn in temp_connections:
            try:
                self._pool.put_nowait(conn)
            except asyncio.QueueFull:
                to_remove.append(conn)
        
        # Close removed connections
        for conn in to_remove:
            self._metrics.total_connections -= 1
            # Note: Supabase client doesn't have explicit close, 
            # it uses connection pooling internally
    
    @asynccontextmanager
    async def acquire(self) -> AsyncGenerator[Dict[str, Any], None]:
        """Acquire a connection from the pool"""
        if self._closed:
            raise RuntimeError("Connection pool is closed")
        
        self._metrics.waiting_requests += 1
        
        async with self._semaphore:
            self._metrics.waiting_requests -= 1
            
            try:
                # Try to get from pool without waiting
                conn = self._pool.get_nowait()
            except asyncio.QueueEmpty:
                # Create new connection if pool is empty
                conn = await self._create_connection()
            
            self._metrics.active_connections += 1
            
            try:
                conn["last_used"] = time.time()
                conn["use_count"] += 1
                yield conn
            finally:
                self._metrics.active_connections -= 1
                
                # Return connection to pool if still valid
                try:
                    self._pool.put_nowait(conn)
                except asyncio.QueueFull:
                    self._metrics.total_connections -= 1
    
    async def execute_with_metrics(
        self,
        operation: str,
        query_func,
        *args,
        **kwargs
    ) -> Any:
        """Execute a query with metrics collection"""
        start_time = time.time()
        failed = False
        
        try:
            async with self.acquire() as conn:
                result = await query_func(conn["client"], *args, **kwargs)
                return result
        except Exception as e:
            failed = True
            raise
        finally:
            duration_ms = (time.time() - start_time) * 1000
            self._metrics.record_query(duration_ms, failed)
            
            if duration_ms > 1000:
                logger.warning(
                    "Slow query detected",
                    operation=operation,
                    duration_ms=round(duration_ms, 2)
                )
    
    def get_metrics(self) -> Dict[str, Any]:
        """Get current pool metrics"""
        return self._metrics.to_dict()
    
    async def close(self):
        """Close the connection pool"""
        self._closed = True
        
        if self._cleanup_task:
            self._cleanup_task.cancel()
            try:
                await self._cleanup_task
            except asyncio.CancelledError:
                pass
        
        # Drain and close all connections
        while not self._pool.empty():
            try:
                conn = self._pool.get_nowait()
                self._metrics.total_connections -= 1
            except asyncio.QueueEmpty:
                break
        
        logger.info("Connection pool closed")


# Global pool instance
_pool_instance: Optional[ConnectionPool] = None


async def get_pool() -> ConnectionPool:
    """Get or create the global connection pool"""
    global _pool_instance
    
    if _pool_instance is None:
        _pool_instance = ConnectionPool()
        await _pool_instance.initialize()
    
    return _pool_instance


async def close_pool():
    """Close the global connection pool"""
    global _pool_instance
    
    if _pool_instance:
        await _pool_instance.close()
        _pool_instance = None


@with_retry()
async def execute_query(
    table: str,
    operation: str,
    *args,
    **kwargs
) -> Any:
    """
    Execute a database query with connection pooling and retry logic
    
    Args:
        table: Table name
        operation: Operation type (select, insert, update, delete, etc.)
        *args, **kwargs: Arguments for the operation
    
    Returns:
        Query result
    """
    pool = await get_pool()
    
    async def query_func(client, *q_args, **q_kwargs):
        table_ref = client.table(table)
        method = getattr(table_ref, operation)
        response = method(*q_args, **q_kwargs)
        
        # Handle async response
        if asyncio.iscoroutine(response):
            response = await response
        
        return response
    
    return await pool.execute_with_metrics(
        f"{table}.{operation}",
        query_func,
        *args,
        **kwargs
    )


async def health_check() -> Dict[str, Any]:
    """Check database health"""
    try:
        pool = await get_pool()
        
        # Try a simple query
        start_time = time.time()
        async with pool.acquire() as conn:
            # Simple health check query
            response = conn["client"].table("apps").select("count", count="exact").limit(0).execute()
        
        response_time_ms = (time.time() - start_time) * 1000
        
        return {
            "status": "healthy",
            "response_time_ms": round(response_time_ms, 2),
            "metrics": pool.get_metrics(),
        }
    except Exception as e:
        return {
            "status": "unhealthy",
            "error": str(e),
            "metrics": _pool_instance.get_metrics() if _pool_instance else None,
        }
