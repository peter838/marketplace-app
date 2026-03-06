"""
Analytics and Monitoring Module
Tracks app usage, performance metrics, and user behavior
"""
import time
import json
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Callable
from dataclasses import dataclass, asdict
from functools import wraps
from collections import defaultdict
import asyncio
from contextvars import ContextVar

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Context variable for request tracking
request_context: ContextVar[Dict[str, Any]] = ContextVar('request_context', default={})


@dataclass
class AppEvent:
    """Application event for analytics"""
    event_type: str
    app_slug: Optional[str]
    user_id: Optional[str]
    session_id: Optional[str]
    metadata: Dict[str, Any]
    timestamp: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "event_type": self.event_type,
            "app_slug": self.app_slug,
            "user_id": self.user_id,
            "session_id": self.session_id,
            "metadata": self.metadata,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class PerformanceMetric:
    """Performance metric data"""
    metric_name: str
    value: float
    unit: str
    labels: Dict[str, str]
    timestamp: datetime
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "metric_name": self.metric_name,
            "value": self.value,
            "unit": self.unit,
            "labels": self.labels,
            "timestamp": self.timestamp.isoformat(),
        }


class AnalyticsBuffer:
    """
    Buffer for analytics events with batch processing
    Reduces database writes by batching events
    """
    
    def __init__(
        self,
        max_size: int = 100,
        flush_interval: float = 30.0,
        max_retries: int = 3
    ):
        self.max_size = max_size
        self.flush_interval = flush_interval
        self.max_retries = max_retries
        
        self._events: List[AppEvent] = []
        self._metrics: List[PerformanceMetric] = []
        self._lock = asyncio.Lock()
        self._flush_task: Optional[asyncio.Task] = None
        self._running = False
        
    async def start(self):
        """Start the background flush task"""
        self._running = True
        self._flush_task = asyncio.create_task(self._flush_loop())
        logger.info("Analytics buffer started")
    
    async def stop(self):
        """Stop the buffer and flush remaining events"""
        self._running = False
        
        if self._flush_task:
            self._flush_task.cancel()
            try:
                await self._flush_task
            except asyncio.CancelledError:
                pass
        
        # Final flush
        await self.flush()
        logger.info("Analytics buffer stopped")
    
    async def _flush_loop(self):
        """Background task to periodically flush events"""
        while self._running:
            try:
                await asyncio.sleep(self.flush_interval)
                await self.flush()
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error("Error in analytics flush loop", error=str(e))
    
    async def add_event(self, event: AppEvent):
        """Add an event to the buffer"""
        async with self._lock:
            self._events.append(event)
            
            if len(self._events) >= self.max_size:
                asyncio.create_task(self.flush())
    
    async def add_metric(self, metric: PerformanceMetric):
        """Add a metric to the buffer"""
        async with self._lock:
            self._metrics.append(metric)
            
            if len(self._metrics) >= self.max_size:
                asyncio.create_task(self.flush())
    
    async def flush(self):
        """Flush all buffered events and metrics to storage"""
        async with self._lock:
            events_to_flush = self._events.copy()
            metrics_to_flush = self._metrics.copy()
            self._events.clear()
            self._metrics.clear()
        
        if not events_to_flush and not metrics_to_flush:
            return
        
        # Retry logic for failed writes
        for attempt in range(self.max_retries):
            try:
                await self._write_to_storage(events_to_flush, metrics_to_flush)
                logger.debug(
                    f"Flushed {len(events_to_flush)} events and {len(metrics_to_flush)} metrics"
                )
                return
            except Exception as e:
                if attempt == self.max_retries - 1:
                    logger.error(
                        f"Failed to flush analytics after {self.max_retries} attempts",
                        error=str(e),
                        events_count=len(events_to_flush),
                        metrics_count=len(metrics_to_flush)
                    )
                else:
                    await asyncio.sleep(0.5 * (2 ** attempt))  # Exponential backoff
    
    async def _write_to_storage(
        self,
        events: List[AppEvent],
        metrics: List[PerformanceMetric]
    ):
        """Write events and metrics to storage (Supabase)"""
        if not settings.ENABLE_ANALYTICS:
            return
        
        try:
            from app.db.supabase import get_supabase_client
            client = get_supabase_client()
            
            # Write events
            if events:
                events_data = [e.to_dict() for e in events]
                client.table("app_events").insert(events_data).execute()
            
            # Write metrics
            if metrics:
                metrics_data = [m.to_dict() for m in metrics]
                client.table("performance_metrics").insert(metrics_data).execute()
                
        except Exception as e:
            logger.error("Failed to write analytics to storage", error=str(e))
            raise


# Global analytics buffer instance
_analytics_buffer: Optional[AnalyticsBuffer] = None


async def get_analytics_buffer() -> AnalyticsBuffer:
    """Get or create the global analytics buffer"""
    global _analytics_buffer
    
    if _analytics_buffer is None:
        _analytics_buffer = AnalyticsBuffer()
        await _analytics_buffer.start()
    
    return _analytics_buffer


async def stop_analytics():
    """Stop the analytics buffer"""
    global _analytics_buffer
    
    if _analytics_buffer:
        await _analytics_buffer.stop()
        _analytics_buffer = None


# Event tracking functions
async def track_event(
    event_type: str,
    app_slug: Optional[str] = None,
    metadata: Optional[Dict[str, Any]] = None
):
    """Track an application event"""
    if not settings.ENABLE_ANALYTICS:
        return
    
    ctx = request_context.get()
    
    event = AppEvent(
        event_type=event_type,
        app_slug=app_slug,
        user_id=ctx.get("user_id"),
        session_id=ctx.get("session_id"),
        metadata=metadata or {},
        timestamp=datetime.utcnow()
    )
    
    buffer = await get_analytics_buffer()
    await buffer.add_event(event)


async def track_metric(
    metric_name: str,
    value: float,
    unit: str = "count",
    labels: Optional[Dict[str, str]] = None
):
    """Track a performance metric"""
    if not settings.ENABLE_ANALYTICS:
        return
    
    metric = PerformanceMetric(
        metric_name=metric_name,
        value=value,
        unit=unit,
        labels=labels or {},
        timestamp=datetime.utcnow()
    )
    
    buffer = await get_analytics_buffer()
    await buffer.add_metric(metric)


# Decorator for tracking function execution
def track_execution(
    metric_name: str,
    track_args: bool = False,
    track_result: bool = False
):
    """Decorator to track function execution time and success"""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            success = True
            
            try:
                result = await func(*args, **kwargs)
                return result
            except Exception as e:
                success = False
                raise
            finally:
                duration_ms = (time.time() - start_time) * 1000
                
                metadata = {
                    "function": func.__name__,
                    "module": func.__module__,
                    "success": success,
                    "duration_ms": duration_ms,
                }
                
                if track_args:
                    metadata["args_count"] = len(args)
                    metadata["kwargs_keys"] = list(kwargs.keys())
                
                asyncio.create_task(track_metric(
                    metric_name,
                    duration_ms,
                    "milliseconds",
                    metadata
                ))
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            success = True
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                success = False
                raise
            finally:
                duration_ms = (time.time() - start_time) * 1000
                
                metadata = {
                    "function": func.__name__,
                    "module": func.__module__,
                    "success": success,
                    "duration_ms": duration_ms,
                }
                
                if track_args:
                    metadata["args_count"] = len(args)
                    metadata["kwargs_keys"] = list(kwargs.keys())
                
                asyncio.create_task(track_metric(
                    metric_name,
                    duration_ms,
                    "milliseconds",
                    metadata
                ))
        
        return async_wrapper if asyncio.iscoroutinefunction(func) else sync_wrapper
    return decorator


# App-specific analytics
class AppAnalytics:
    """Analytics helper for app-related events"""
    
    @staticmethod
    async def track_view(app_slug: str, source: Optional[str] = None):
        """Track app page view"""
        await track_event(
            "app_view",
            app_slug,
            {"source": source or "direct"}
        )
    
    @staticmethod
    async def track_install(app_slug: str, user_id: Optional[str] = None):
        """Track app installation"""
        await track_event(
            "app_install",
            app_slug,
            {"user_id": user_id}
        )
    
    @staticmethod
    async def track_search(query: str, results_count: int):
        """Track search query"""
        await track_event(
            "search",
            None,
            {
                "query": query,
                "results_count": results_count,
                "query_length": len(query)
            }
        )
    
    @staticmethod
    async def track_category_view(category_slug: str):
        """Track category filter usage"""
        await track_event(
            "category_view",
            None,
            {"category": category_slug}
        )
    
    @staticmethod
    async def track_sort_usage(sort_option: str):
        """Track sort option usage"""
        await track_event(
            "sort_usage",
            None,
            {"sort_by": sort_option}
        )


# Performance monitoring
class PerformanceMonitor:
    """Monitor application performance metrics"""
    
    def __init__(self):
        self._request_times: List[float] = []
        self._error_counts: Dict[str, int] = defaultdict(int)
        self._request_counts: Dict[str, int] = defaultdict(int)
    
    def record_request(self, endpoint: str, duration_ms: float, status_code: int):
        """Record API request metrics"""
        self._request_times.append(duration_ms)
        self._request_counts[endpoint] += 1
        
        if status_code >= 400:
            self._error_counts[f"{endpoint}:{status_code}"] += 1
        
        # Keep only last 1000 request times
        if len(self._request_times) > 1000:
            self._request_times.pop(0)
        
        # Track metric asynchronously
        asyncio.create_task(track_metric(
            "api_request_duration",
            duration_ms,
            "milliseconds",
            {"endpoint": endpoint, "status_code": str(status_code)}
        ))
    
    def get_stats(self) -> Dict[str, Any]:
        """Get performance statistics"""
        if not self._request_times:
            return {
                "avg_response_time_ms": 0,
                "p95_response_time_ms": 0,
                "p99_response_time_ms": 0,
                "total_requests": sum(self._request_counts.values()),
                "error_rate": 0,
            }
        
        sorted_times = sorted(self._request_times)
        total_requests = sum(self._request_counts.values())
        total_errors = sum(self._error_counts.values())
        
        return {
            "avg_response_time_ms": round(sum(sorted_times) / len(sorted_times), 2),
            "p95_response_time_ms": round(sorted_times[int(len(sorted_times) * 0.95)], 2),
            "p99_response_time_ms": round(sorted_times[int(len(sorted_times) * 0.99)], 2),
            "total_requests": total_requests,
            "error_rate": round(total_errors / total_requests * 100, 2) if total_requests > 0 else 0,
            "top_endpoints": dict(sorted(
                self._request_counts.items(),
                key=lambda x: x[1],
                reverse=True
            )[:10]),
        }


# Global performance monitor
_performance_monitor = PerformanceMonitor()


def get_performance_monitor() -> PerformanceMonitor:
    """Get the global performance monitor"""
    return _performance_monitor
