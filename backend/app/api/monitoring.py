"""Monitoring and metrics API endpoints."""
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from typing import Optional

from app.core.performance_monitor import get_monitor, check_performance_alerts
from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/monitoring", tags=["monitoring"])


class MetricSummaryResponse(BaseModel):
    metric_name: str
    count: int
    avg_ms: float
    min_ms: float
    max_ms: float


class PerformanceAlert(BaseModel):
    severity: str
    metric: str
    message: str
    value: float
    threshold: float


class SystemMetricsResponse(BaseModel):
    metrics: list[MetricSummaryResponse]
    alerts: list[PerformanceAlert]
    timestamp: str


@router.get("/metrics", response_model=SystemMetricsResponse)
async def get_system_metrics(minutes: int = 5):
    """Get system performance metrics and alerts."""
    monitor = get_monitor()
    summaries = monitor.get_all_summaries(minutes)
    alerts = await check_performance_alerts()
    
    from datetime import datetime
    
    return SystemMetricsResponse(
        metrics=[
            MetricSummaryResponse(
                metric_name=name,
                count=s.count,
                avg_ms=round(s.avg, 2),
                min_ms=round(s.min, 2) if s.min != float('inf') else 0,
                max_ms=round(s.max, 2),
            )
            for name, s in summaries.items()
        ],
        alerts=[PerformanceAlert(**a) for a in alerts],
        timestamp=datetime.utcnow().isoformat(),
    )


@router.get("/health/detailed")
async def get_detailed_health():
    """Get detailed health status including performance."""
    from app.core.health import health_checker
    from app.core.cache import get_cache
    
    basic_health = await health_checker.check_all()
    cache = get_cache()
    
    # Check cache health
    try:
        await cache.set("health_check", "ok", ttl=10)
        cache_value = await cache.get("health_check")
        cache_healthy = cache_value == "ok"
    except Exception as e:
        logger.error("Cache health check failed", error=str(e))
        cache_healthy = False
    
    return {
        "status": "healthy" if basic_health.status == "healthy" else "degraded",
        "checks": basic_health.checks,
        "cache": "healthy" if cache_healthy else "unhealthy",
        "timestamp": basic_health.timestamp,
    }
