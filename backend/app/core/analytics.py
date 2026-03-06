"""
Analytics and tracking module for the marketplace platform.
Tracks user interactions, app performance, and business metrics.
"""
import json
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from functools import wraps

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class AnalyticsEvent:
    """Represents a single analytics event."""
    
    def __init__(
        self,
        event_type: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        properties: Optional[Dict[str, Any]] = None,
        timestamp: Optional[datetime] = None
    ):
        self.event_type = event_type
        self.user_id = user_id
        self.session_id = session_id
        self.properties = properties or {}
        self.timestamp = timestamp or datetime.utcnow()
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            'event_type': self.event_type,
            'user_id': self.user_id,
            'session_id': self.session_id,
            'properties': self.properties,
            'timestamp': self.timestamp.isoformat(),
        }


class AnalyticsTracker:
    """Tracks analytics events with buffering and batching."""
    
    def __init__(self, buffer_size: int = 100, flush_interval: int = 60):
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.buffer: List[AnalyticsEvent] = []
        self.last_flush = time.time()
    
    def track(
        self,
        event_type: str,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        **properties
    ) -> None:
        """Track an analytics event."""
        event = AnalyticsEvent(
            event_type=event_type,
            user_id=user_id,
            session_id=session_id,
            properties=properties
        )
        
        self.buffer.append(event)
        
        # Flush if buffer is full or interval has passed
        if (len(self.buffer) >= self.buffer_size or 
            time.time() - self.last_flush >= self.flush_interval):
            self.flush()
    
    def flush(self) -> None:
        """Flush buffered events to storage/analytics service."""
        if not self.buffer:
            return
        
        events = self.buffer.copy()
        self.buffer = []
        self.last_flush = time.time()
        
        # Log events (in production, send to analytics service)
        for event in events:
            logger.info(
                'analytics_event',
                event_type=event.event_type,
                user_id=event.user_id,
                session_id=event.session_id,
                properties=event.properties,
            )
        
        # TODO: Send to analytics service (e.g., Segment, Mixpanel, Amplitude)
        # await send_to_analytics_service(events)


# Global analytics tracker instance
analytics = AnalyticsTracker()


# Predefined event types
class EventTypes:
    """Standard analytics event types."""
    
    # App interactions
    APP_VIEWED = 'app_viewed'
    APP_INSTALLED = 'app_installed'
    APP_UNINSTALLED = 'app_uninstalled'
    APP_RATED = 'app_rated'
    APP_REVIEWED = 'app_reviewed'
    
    # Search
    SEARCH_PERFORMED = 'search_performed'
    SEARCH_RESULT_CLICKED = 'search_result_clicked'
    
    # Category
    CATEGORY_VIEWED = 'category_viewed'
    CATEGORY_FILTERED = 'category_filtered'
    
    # User actions
    USER_REGISTERED = 'user_registered'
    USER_LOGGED_IN = 'user_logged_in'
    USER_LOGGED_OUT = 'user_logged_out'
    
    # Admin actions
    APP_CREATED = 'app_created'
    APP_UPDATED = 'app_updated'
    APP_PUBLISHED = 'app_published'
    APP_UNPUBLISHED = 'app_unpublished'
    
    # Performance
    PAGE_LOAD_TIME = 'page_load_time'
    API_RESPONSE_TIME = 'api_response_time'
    ERROR_OCCURRED = 'error_occurred'


def track_event(event_type: str, **properties):
    """Decorator to track function calls as analytics events."""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            result = await func(*args, **kwargs)
            analytics.track(
                event_type=event_type,
                properties={
                    'function': func.__name__,
                    'module': func.__module__,
                    **properties
                }
            )
            return result
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            result = func(*args, **kwargs)
            analytics.track(
                event_type=event_type,
                properties={
                    'function': func.__name__,
                    'module': func.__module__,
                    **properties
                }
            )
            return result
        
        return async_wrapper if func.__code__.co_flags & 0x80 else sync_wrapper
    return decorator


class MetricsCollector:
    """Collects and aggregates metrics for monitoring."""
    
    def __init__(self):
        self.metrics: Dict[str, List[float]] = {}
        self.counters: Dict[str, int] = {}
    
    def record(self, metric_name: str, value: float) -> None:
        """Record a metric value."""
        if metric_name not in self.metrics:
            self.metrics[metric_name] = []
        self.metrics[metric_name].append(value)
    
    def increment(self, counter_name: str, amount: int = 1) -> None:
        """Increment a counter."""
        self.counters[counter_name] = self.counters.get(counter_name, 0) + amount
    
    def get_stats(self, metric_name: str) -> Dict[str, float]:
        """Get statistics for a metric."""
        values = self.metrics.get(metric_name, [])
        if not values:
            return {}
        
        return {
            'count': len(values),
            'min': min(values),
            'max': max(values),
            'avg': sum(values) / len(values),
            'p95': sorted(values)[int(len(values) * 0.95)] if len(values) > 20 else max(values),
        }
    
    def get_counter(self, counter_name: str) -> int:
        """Get counter value."""
        return self.counters.get(counter_name, 0)
    
    def reset(self) -> None:
        """Reset all metrics."""
        self.metrics = {}
        self.counters = {}


# Global metrics collector
metrics = MetricsCollector()


class PerformanceMonitor:
    """Monitor API and page performance."""
    
    @staticmethod
    def time_api_call(endpoint: str):
        """Context manager to time API calls."""
        class Timer:
            def __enter__(self):
                self.start = time.time()
                return self
            
            def __exit__(self, *args):
                duration = (time.time() - self.start) * 1000  # Convert to ms
                metrics.record(f'api_{endpoint}_duration_ms', duration)
                analytics.track(
                    EventTypes.API_RESPONSE_TIME,
                    endpoint=endpoint,
                    duration_ms=duration
                )
        
        return Timer()
    
    @staticmethod
    def track_page_load(page: str, load_time_ms: float) -> None:
        """Track page load time."""
        metrics.record(f'page_{page}_load_ms', load_time_ms)
        analytics.track(
            EventTypes.PAGE_LOAD_TIME,
            page=page,
            load_time_ms=load_time_ms
        )


# Business metrics helpers
def track_app_installation(app_id: str, user_id: str, source: str = 'marketplace') -> None:
    """Track app installation."""
    analytics.track(
        EventTypes.APP_INSTALLED,
        user_id=user_id,
        properties={
            'app_id': app_id,
            'source': source,
        }
    )


def track_search(query: str, results_count: int, user_id: Optional[str] = None) -> None:
    """Track search query."""
    analytics.track(
        EventTypes.SEARCH_PERFORMED,
        user_id=user_id,
        properties={
            'query': query,
            'results_count': results_count,
            'has_results': results_count > 0,
        }
    )


def track_app_view(app_id: str, user_id: Optional[str] = None, source: str = 'direct') -> None:
    """Track app page view."""
    analytics.track(
        EventTypes.APP_VIEWED,
        user_id=user_id,
        properties={
            'app_id': app_id,
            'source': source,
        }
    )
