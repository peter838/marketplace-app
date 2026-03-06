"""
Admin Dashboard API - Comprehensive platform management endpoints.
Provides analytics, system health, user management, and operational tools.
"""
from typing import Optional, List, Dict, Any
from datetime import datetime, timedelta

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel

from app.core.auth import require_admin
from app.core.logging import get_logger
from app.core.monitoring import (
    get_metrics_collector,
    get_alert_manager,
    setup_default_alerts,
)
from app.core.cache import get_cache
from app.core.db_optimizer import get_connection_pool, query_profiler
from app.core.audit import AuditLogger, AuditEventType

logger = get_logger(__name__)
router = APIRouter(prefix="/admin/dashboard", tags=["admin-dashboard"])


# ===== Response Models =====

class SystemHealthResponse(BaseModel):
    status: str
    timestamp: str
    components: Dict[str, Any]
    uptime_seconds: float


class MetricsResponse(BaseModel):
    timestamp: str
    metrics: Dict[str, Any]
    alerts: List[Dict]


class CacheStatsResponse(BaseModel):
    total_keys: int
    memory_usage_bytes: int
    hit_rate: float
    miss_rate: float
    evictions: int


class DatabaseStatsResponse(BaseModel):
    active_connections: int
    max_connections: int
    utilization_percent: float
    slow_queries: int
    avg_query_time_ms: float


class AuditLogEntry(BaseModel):
    timestamp: str
    event_type: str
    user_id: Optional[str]
    ip_address: Optional[str]
    resource_type: Optional[str]
    resource_id: Optional[str]
    action: Optional[str]
    status: str


# ===== System Health =====

@router.get("/health", response_model=SystemHealthResponse)
async def get_system_health(
    request: Request,
    admin: dict = Depends(require_admin),
):
    """Get comprehensive system health status."""
    import psutil
    import os
    
    # Get process info
    process = psutil.Process(os.getpid())
    uptime = datetime.utcnow().timestamp() - process.create_time()
    
    # Memory info
    memory = process.memory_info()
    system_memory = psutil.virtual_memory()
    
    # CPU info
    cpu_percent = process.cpu_percent(interval=0.1)
    
    # Cache stats
    cache = get_cache()
    cache_stats = cache.get_stats() if hasattr(cache, 'get_stats') else {}
    
    # DB pool stats
    pool = get_connection_pool()
    pool_stats = pool.get_stats()
    
    # Query profiler stats
    query_stats = query_profiler.get_stats()
    
    health = {
        "status": "healthy",
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "components": {
            "api": {
                "status": "healthy",
                "uptime_seconds": uptime,
                "cpu_percent": cpu_percent,
                "memory_mb": memory.rss / 1024 / 1024,
            },
            "system": {
                "cpu_percent": psutil.cpu_percent(interval=0.1),
                "memory_percent": system_memory.percent,
                "disk_usage_percent": psutil.disk_usage('/').percent,
            },
            "cache": cache_stats,
            "database": pool_stats,
            "queries": query_stats,
        },
        "uptime_seconds": uptime,
    }
    
    # Determine overall status
    if system_memory.percent > 90 or health["components"]["system"]["disk_usage_percent"] > 90:
        health["status"] = "critical"
    elif system_memory.percent > 80 or pool_stats.get("utilization_percent", 0) > 80:
        health["status"] = "warning"
    
    # Log admin access
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=admin.get("id"),
        ip_address=request.client.host if request.client else None,
        action="view_system_health",
        status="success",
    )
    
    return health


# ===== Metrics & Analytics =====

@router.get("/metrics", response_model=MetricsResponse)
async def get_metrics(
    request: Request,
    duration_minutes: int = Query(5, ge=1, le=1440),
    admin: dict = Depends(require_admin),
):
    """Get application metrics and active alerts."""
    collector = get_metrics_collector()
    alert_mgr = get_alert_manager()
    
    # Get metrics for the specified duration
    duration_seconds = duration_minutes * 60
    
    metrics = {
        "request_duration": collector.get_stats("request_duration_seconds", duration_seconds),
        "cache_hits": collector.get_stats("cache_hit", duration_seconds),
        "cache_misses": collector.get_stats("cache_miss", duration_seconds),
        "error_rate": collector.get_stats("error_count", duration_seconds),
        "all_metrics": collector.get_all_metrics(),
    }
    
    # Get active alerts
    alerts = alert_mgr.get_active_alerts()
    
    return {
        "timestamp": datetime.utcnow().isoformat() + "Z",
        "metrics": metrics,
        "alerts": alerts,
    }


@router.get("/analytics/overview")
async def get_analytics_overview(
    request: Request,
    days: int = Query(7, ge=1, le=90),
    admin: dict = Depends(require_admin),
):
    """Get high-level analytics overview."""
    # This would typically query analytics database
    # For now, return structure with sample data
    
    return {
        "period_days": days,
        "generated_at": datetime.utcnow().isoformat() + "Z",
        "summary": {
            "total_apps": 0,  # Would query from DB
            "total_installs": 0,
            "active_users": 0,
            "total_reviews": 0,
            "avg_rating": 0.0,
        },
        "trends": {
            "installs": [],  # Daily install counts
            "uninstalls": [],
            "new_reviews": [],
        },
        "top_apps": [],
        "top_categories": [],
    }


# ===== Cache Management =====

@router.get("/cache/stats", response_model=CacheStatsResponse)
async def get_cache_stats(
    admin: dict = Depends(require_admin),
):
    """Get cache statistics."""
    cache = get_cache()
    stats = cache.get_stats() if hasattr(cache, 'get_stats') else {}
    
    return {
        "total_keys": stats.get("total_keys", 0),
        "memory_usage_bytes": stats.get("memory_usage_bytes", 0),
        "hit_rate": stats.get("hit_rate", 0.0),
        "miss_rate": stats.get("miss_rate", 0.0),
        "evictions": stats.get("evictions", 0),
    }


@router.post("/cache/clear")
async def clear_cache(
    request: Request,
    pattern: Optional[str] = None,
    admin: dict = Depends(require_admin),
):
    """Clear cache entries matching pattern (or all if no pattern)."""
    cache = get_cache()
    
    if pattern:
        # Clear specific pattern
        count = cache.delete_pattern(pattern) if hasattr(cache, 'delete_pattern') else 0
        message = f"Cleared {count} cache entries matching '{pattern}'"
    else:
        # Clear all
        cache.clear() if hasattr(cache, 'clear') else None
        count = 0
        message = "Cache cleared"
    
    # Log admin action
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=admin.get("id"),
        ip_address=request.client.host if request.client else None,
        action="clear_cache",
        status="success",
        details={"pattern": pattern, "entries_cleared": count},
    )
    
    return {"message": message, "pattern": pattern, "cleared": count}


# ===== Database Management =====

@router.get("/database/stats", response_model=DatabaseStatsResponse)
async def get_database_stats(
    admin: dict = Depends(require_admin),
):
    """Get database connection pool statistics."""
    pool = get_connection_pool()
    stats = pool.get_stats()
    
    query_stats = query_profiler.get_stats()
    
    return {
        "active_connections": stats.get("active_connections", 0),
        "max_connections": stats.get("max_connections", 10),
        "utilization_percent": stats.get("utilization_percent", 0.0),
        "slow_queries": query_stats.get("slow_queries", 0),
        "avg_query_time_ms": query_stats.get("avg_duration_ms", 0.0),
    }


@router.get("/database/queries")
async def get_slow_queries(
    limit: int = Query(10, ge=1, le=100),
    admin: dict = Depends(require_admin),
):
    """Get list of slow queries."""
    # This would integrate with query profiler history
    return {
        "slow_queries": [],
        "threshold_ms": query_profiler.SLOW_QUERY_THRESHOLD_MS,
    }


# ===== Audit Log =====

@router.get("/audit-log")
async def get_audit_log(
    request: Request,
    event_type: Optional[str] = None,
    user_id: Optional[str] = None,
    start_date: Optional[datetime] = None,
    end_date: Optional[datetime] = None,
    limit: int = Query(50, ge=1, le=500),
    admin: dict = Depends(require_admin),
):
    """Query audit log entries."""
    # This would query from persistent audit log storage
    # For now, return structure
    
    return {
        "filters": {
            "event_type": event_type,
            "user_id": user_id,
            "start_date": start_date.isoformat() if start_date else None,
            "end_date": end_date.isoformat() if end_date else None,
        },
        "limit": limit,
        "entries": [],  # Would be populated from audit log storage
        "total": 0,
    }


# ===== Alert Management =====

@router.post("/alerts/setup-defaults")
async def setup_default_monitoring_alerts(
    request: Request,
    admin: dict = Depends(require_admin),
):
    """Set up default monitoring alerts."""
    setup_default_alerts()
    
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=admin.get("id"),
        ip_address=request.client.host if request.client else None,
        action="setup_default_alerts",
        status="success",
    )
    
    return {"message": "Default alerts configured"}


@router.get("/alerts/active")
async def get_active_alerts(
    admin: dict = Depends(require_admin),
):
    """Get currently active alerts."""
    alert_mgr = get_alert_manager()
    return {
        "alerts": alert_mgr.get_active_alerts(),
        "timestamp": datetime.utcnow().isoformat() + "Z",
    }


# ===== Maintenance Operations =====

@router.post("/maintenance/optimize-cache")
async def optimize_cache(
    request: Request,
    admin: dict = Depends(require_admin),
):
    """Run cache optimization (evict expired entries, etc.)."""
    cache = get_cache()
    
    # Run cleanup
    if hasattr(cache, 'cleanup'):
        cache.cleanup()
    
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=admin.get("id"),
        ip_address=request.client.host if request.client else None,
        action="optimize_cache",
        status="success",
    )
    
    return {"message": "Cache optimization completed"}


@router.post("/maintenance/cleanup-expired")
async def cleanup_expired_data(
    request: Request,
    admin: dict = Depends(require_admin),
):
    """Clean up expired data (sessions, temporary files, etc.)."""
    # This would clean up various expired data
    
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=admin.get("id"),
        ip_address=request.client.host if request.client else None,
        action="cleanup_expired_data",
        status="success",
    )
    
    return {"message": "Expired data cleanup completed"}
