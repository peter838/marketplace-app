"""
Prometheus Metrics for Business KPIs and System Health
"""
from prometheus_client import Counter, Histogram, Gauge, Info, generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response
from typing import Optional
import time

# Business Metrics
app_installs_total = Counter(
    'marketplace_app_installs_total',
    'Total app installs',
    ['app_slug', 'category']
)

app_views_total = Counter(
    'marketplace_app_views_total',
    'Total app detail page views',
    ['app_slug']
)

search_queries_total = Counter(
    'marketplace_search_queries_total',
    'Total search queries',
    ['has_results', 'category']
)

api_requests_total = Counter(
    'marketplace_api_requests_total',
    'Total API requests',
    ['method', 'endpoint', 'status_code']
)

# Performance Metrics
request_duration_seconds = Histogram(
    'marketplace_request_duration_seconds',
    'Request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0, 2.5, 5.0, 10.0]
)

db_query_duration_seconds = Histogram(
    'marketplace_db_query_duration_seconds',
    'Database query duration in seconds',
    ['operation', 'table'],
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5, 1.0]
)

search_latency_seconds = Histogram(
    'marketplace_search_latency_seconds',
    'Search operation latency',
    buckets=[0.001, 0.005, 0.01, 0.025, 0.05, 0.1, 0.25, 0.5]
)

# System Metrics
active_users = Gauge(
    'marketplace_active_users',
    'Number of active users (sessions)'
)

cache_hits_total = Counter(
    'marketplace_cache_hits_total',
    'Total cache hits',
    ['cache_name']
)

cache_misses_total = Counter(
    'marketplace_cache_misses_total',
    'Total cache misses',
    ['cache_name']
)

background_jobs_total = Counter(
    'marketplace_background_jobs_total',
    'Total background jobs processed',
    ['job_type', 'status']
)

# Connection Pool Metrics
db_pool_connections = Gauge(
    'marketplace_db_pool_connections',
    'Database pool connection count',
    ['state']  # active, idle, waiting
)

redis_pool_connections = Gauge(
    'marketplace_redis_pool_connections',
    'Redis pool connection count',
    ['state']
)

# Feature Flag Metrics
feature_flag_evaluations_total = Counter(
    'marketplace_feature_flag_evaluations_total',
    'Total feature flag evaluations',
    ['flag_name', 'result']
)

# Application Info
app_info = Info(
    'marketplace_app',
    'Application information'
)


class MetricsCollector:
    """Helper class for collecting and exposing metrics."""
    
    def __init__(self):
        self._request_start_times: dict = {}
    
    def record_app_install(self, app_slug: str, category: str = "unknown") -> None:
        """Record an app installation."""
        app_installs_total.labels(app_slug=app_slug, category=category).inc()
    
    def record_app_view(self, app_slug: str) -> None:
        """Record an app detail page view."""
        app_views_total.labels(app_slug=app_slug).inc()
    
    def record_search(self, has_results: bool, category: Optional[str] = None) -> None:
        """Record a search query."""
        search_queries_total.labels(
            has_results=str(has_results).lower(),
            category=category or "all"
        ).inc()
    
    def record_api_request(self, method: str, endpoint: str, status_code: int) -> None:
        """Record an API request."""
        api_requests_total.labels(
            method=method.upper(),
            endpoint=endpoint,
            status_code=str(status_code)
        ).inc()
    
    def start_request_timer(self, request_id: str) -> None:
        """Start timing a request."""
        self._request_start_times[request_id] = time.time()
    
    def record_request_duration(self, request_id: str, method: str, endpoint: str) -> None:
        """Record request duration."""
        start_time = self._request_start_times.pop(request_id, None)
        if start_time:
            duration = time.time() - start_time
            request_duration_seconds.labels(method=method.upper(), endpoint=endpoint).observe(duration)
    
    def record_db_query(self, operation: str, table: str, duration: float) -> None:
        """Record database query duration."""
        db_query_duration_seconds.labels(operation=operation, table=table).observe(duration)
    
    def record_cache_hit(self, cache_name: str = "default") -> None:
        """Record a cache hit."""
        cache_hits_total.labels(cache_name=cache_name).inc()
    
    def record_cache_miss(self, cache_name: str = "default") -> None:
        """Record a cache miss."""
        cache_misses_total.labels(cache_name=cache_name).inc()
    
    def record_background_job(self, job_type: str, status: str) -> None:
        """Record a background job completion."""
        background_jobs_total.labels(job_type=job_type, status=status).inc()
    
    def record_feature_flag_evaluation(self, flag_name: str, result: bool) -> None:
        """Record a feature flag evaluation."""
        feature_flag_evaluations_total.labels(
            flag_name=flag_name,
            result=str(result).lower()
        ).inc()
    
    def set_active_users(self, count: int) -> None:
        """Set the number of active users."""
        active_users.set(count)
    
    def update_db_pool_metrics(self, active: int, idle: int, waiting: int) -> None:
        """Update database pool metrics."""
        db_pool_connections.labels(state="active").set(active)
        db_pool_connections.labels(state="idle").set(idle)
        db_pool_connections.labels(state="waiting").set(waiting)
    
    def set_app_info(self, version: str, environment: str) -> None:
        """Set application information."""
        app_info.info({
            'version': version,
            'environment': environment,
        })


# Global collector instance
metrics_collector = MetricsCollector()


def get_metrics_response() -> Response:
    """Generate Prometheus metrics response."""
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST,
    )
