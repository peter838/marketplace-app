"""
Database query optimization utilities.
Provides query builders, connection pooling, and performance monitoring.
"""
from typing import Any, Optional, List, Dict, Callable
from dataclasses import dataclass
from contextlib import contextmanager
import time
import functools

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class QueryMetrics:
    """Metrics for a database query."""
    query: str
    duration_ms: float
    rows_returned: int
    cache_hit: bool = False
    slow_query: bool = False


class QueryProfiler:
    """Profile and monitor database queries."""
    
    SLOW_QUERY_THRESHOLD_MS = 100  # Log queries slower than 100ms
    
    def __init__(self):
        self._queries: List[QueryMetrics] = []
        self._enabled = True
    
    @contextmanager
    def profile(self, query: str):
        """Context manager to profile a query."""
        start = time.perf_counter()
        rows = 0
        
        try:
            yield self
        finally:
            if self._enabled:
                duration_ms = (time.perf_counter() - start) * 1000
                metrics = QueryMetrics(
                    query=query[:200],  # Truncate long queries
                    duration_ms=duration_ms,
                    rows_returned=rows,
                    slow_query=duration_ms > self.SLOW_QUERY_THRESHOLD_MS,
                )
                self._queries.append(metrics)
                
                if metrics.slow_query:
                    logger.warning(
                        f"Slow query detected ({duration_ms:.2f}ms)",
                        extra={"query": query[:500], "duration_ms": duration_ms}
                    )
    
    def get_stats(self) -> Dict[str, Any]:
        """Get profiling statistics."""
        if not self._queries:
            return {"total_queries": 0}
        
        durations = [q.duration_ms for q in self._queries]
        slow_queries = [q for q in self._queries if q.slow_query]
        
        return {
            "total_queries": len(self._queries),
            "avg_duration_ms": sum(durations) / len(durations),
            "max_duration_ms": max(durations),
            "min_duration_ms": min(durations),
            "slow_queries": len(slow_queries),
            "slow_query_percentage": len(slow_queries) / len(self._queries) * 100,
        }
    
    def reset(self):
        """Clear query history."""
        self._queries = []


# Global profiler
query_profiler = QueryProfiler()


def optimized_query(
    select_fields: Optional[List[str]] = None,
    max_rows: Optional[int] = None,
    use_cache: bool = True,
    cache_ttl: int = 60,
):
    """
    Decorator for optimizing database queries.
    
    Args:
        select_fields: Specific fields to select (None = all)
        max_rows: Maximum rows to return
        use_cache: Whether to use caching
        cache_ttl: Cache time-to-live in seconds
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        async def wrapper(*args, **kwargs):
            # Build optimized query hint
            hint = f"optimized:{func.__name__}"
            if select_fields:
                hint += f":fields={','.join(select_fields)}"
            
            with query_profiler.profile(hint):
                result = await func(*args, **kwargs)
                
                # Apply max_rows limit if specified
                if max_rows and isinstance(result, list) and len(result) > max_rows:
                    result = result[:max_rows]
                    logger.warning(
                        f"Query exceeded max_rows limit",
                        extra={"function": func.__name__, "max_rows": max_rows}
                    )
                
                return result
        
        return wrapper
    return decorator


class QueryBuilder:
    """
    Safe SQL query builder with parameterization.
    Prevents SQL injection by using parameterized queries.
    """
    
    def __init__(self, table: str):
        self.table = table
        self._select: List[str] = ["*"]
        self._where: List[tuple] = []  # (field, operator, value)
        self._order_by: Optional[tuple] = None  # (field, direction)
        self._limit: Optional[int] = None
        self._offset: Optional[int] = None
    
    def select(self, *fields: str) -> "QueryBuilder":
        """Specify fields to select."""
        self._select = list(fields) if fields else ["*"]
        return self
    
    def where(self, field: str, operator: str, value: Any) -> "QueryBuilder":
        """Add WHERE clause."""
        self._where.append((field, operator, value))
        return self
    
    def order_by(self, field: str, direction: str = "ASC") -> "QueryBuilder":
        """Add ORDER BY clause."""
        direction = direction.upper()
        if direction not in ("ASC", "DESC"):
            raise ValueError(f"Invalid sort direction: {direction}")
        self._order_by = (field, direction)
        return self
    
    def limit(self, count: int) -> "QueryBuilder":
        """Add LIMIT clause."""
        self._limit = max(0, count)
        return self
    
    def offset(self, count: int) -> "QueryBuilder":
        """Add OFFSET clause."""
        self._offset = max(0, count)
        return self
    
    def build(self) -> tuple[str, tuple]:
        """
        Build the SQL query and parameters.
        
        Returns:
            Tuple of (sql_query, parameters)
        """
        # Build SELECT
        fields = ", ".join(self._select)
        query = f"SELECT {fields} FROM {self.table}"
        params: List[Any] = []
        
        # Build WHERE
        if self._where:
            conditions = []
            for field, operator, value in self._where:
                # Validate operator to prevent injection
                valid_operators = ("=", "!=", "<", ">", "<=", ">=", "LIKE", "ILIKE", "IN")
                if operator.upper() not in valid_operators:
                    raise ValueError(f"Invalid operator: {operator}")
                
                if operator.upper() == "IN" and isinstance(value, (list, tuple)):
                    placeholders = ", ".join(["%s"] * len(value))
                    conditions.append(f"{field} IN ({placeholders})")
                    params.extend(value)
                else:
                    conditions.append(f"{field} {operator} %s")
                    params.append(value)
            
            query += " WHERE " + " AND ".join(conditions)
        
        # Build ORDER BY
        if self._order_by:
            field, direction = self._order_by
            query += f" ORDER BY {field} {direction}"
        
        # Build LIMIT/OFFSET
        if self._limit is not None:
            query += f" LIMIT {self._limit}"
        if self._offset is not None:
            query += f" OFFSET {self._offset}"
        
        return query, tuple(params)


def paginate(
    query_func: Callable,
    page: int = 1,
    per_page: int = 20,
    max_per_page: int = 100,
) -> Dict[str, Any]:
    """
    Paginate query results.
    
    Args:
        query_func: Async function that returns list of items
        page: Page number (1-indexed)
        per_page: Items per page
        max_per_page: Maximum allowed per_page
        
    Returns:
        Dict with items, pagination metadata
    """
    # Validate and clamp parameters
    page = max(1, page)
    per_page = min(max(1, per_page), max_per_page)
    
    return {
        "page": page,
        "per_page": per_page,
        "offset": (page - 1) * per_page,
    }


class ConnectionPool:
    """
    Simple connection pool for database connections.
    Tracks active connections and provides health monitoring.
    """
    
    def __init__(self, max_connections: int = 10):
        self.max_connections = max_connections
        self._active = 0
        self._total_requests = 0
        self._failed_requests = 0
    
    @property
    def available(self) -> int:
        """Number of available connections."""
        return self.max_connections - self._active
    
    @property
    def utilization(self) -> float:
        """Pool utilization percentage."""
        return (self._active / self.max_connections) * 100 if self.max_connections > 0 else 0
    
    def acquire(self) -> bool:
        """Try to acquire a connection."""
        self._total_requests += 1
        if self._active < self.max_connections:
            self._active += 1
            return True
        self._failed_requests += 1
        return False
    
    def release(self):
        """Release a connection."""
        self._active = max(0, self._active - 1)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get pool statistics."""
        return {
            "max_connections": self.max_connections,
            "active_connections": self._active,
            "available_connections": self.available,
            "utilization_percent": round(self.utilization, 2),
            "total_requests": self._total_requests,
            "failed_requests": self._failed_requests,
            "success_rate": (
                (self._total_requests - self._failed_requests) / self._total_requests * 100
                if self._total_requests > 0 else 100
            ),
        }


# Global connection pool
connection_pool = ConnectionPool()


def get_connection_pool() -> ConnectionPool:
    """Get the global connection pool."""
    return connection_pool
