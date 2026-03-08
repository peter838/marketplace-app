"""
Marketplace Apps Platform - FastAPI Backend
Enhanced with advanced security, performance, and operational features.
"""
import time
import uuid
import asyncio
from contextlib import asynccontextmanager
from datetime import datetime

import sentry_sdk
from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse
from mangum import Mangum

from app.core.config import settings
from app.core.sentry import init_sentry
from app.core.logging import setup_logging, get_logger, RequestLogger
from app.core.health import health_checker, HealthStatus
from app.core.request_limits import RequestSizeLimitMiddleware
from app.core.ip_allowlist import IPAllowlistMiddleware
from app.core.tracing import init_tracing, TracingMiddleware
from app.core.security_headers import SecurityHeadersMiddleware
from app.core.waf import WAFMiddleware, get_waf_engine
from app.core.bot_detection import BotDetectionMiddleware, get_bot_engine
from app.core.edge_cache import EdgeCacheMiddleware, get_cache_manager
from app.core.alerting import get_alerting, record_alert_metric
from app.core.auto_remediation import get_remediation
from app.api import marketplace, admin, batch, enhanced, analytics
from app.core.advanced import (
    search_autocomplete,
    webhook_delivery_system,
    cache_invalidator,
)

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler with graceful shutdown."""
    # Startup
    logger.info(
        "Application starting",
        version=settings.VERSION,
        environment=settings.ENVIRONMENT,
        redis_enabled=settings.redis_enabled,
        features=[
            "waf", "bot_detection", "edge_cache", 
            "alerting", "auto_remediation"
        ]
    )
    
    # Initialize Sentry
    init_sentry()
    
    # Initialize distributed tracing
    init_tracing()
    
    # Initialize cache invalidator
    await cache_invalidator.start()
    
    # Start webhook delivery system
    asyncio.create_task(webhook_delivery_system.start())
    
    # Start alerting check loop
    asyncio.create_task(alerting_check_loop())
    
    yield
    
    # Shutdown
    logger.info("Application shutting down")
    await cache_invalidator.stop()
    webhook_delivery_system.stop()
    await webhook_delivery_system.close()


async def alerting_check_loop():
    """Background task to check alerts periodically"""
    alerting = get_alerting()
    remediation = get_remediation()
    
    while True:
        try:
            # Check all alert rules
            await alerting.check_alerts()
            
            # Process active alerts for auto-remediation
            for alert in alerting.get_active_alerts():
                await remediation.process_alert(alert.rule_name, {
                    "severity": alert.severity.value,
                    "metric_value": alert.metric_value,
                    "threshold": alert.threshold
                })
            
            await asyncio.sleep(30)  # Check every 30 seconds
        except Exception as e:
            logger.error(f"Error in alerting check loop: {e}")
            await asyncio.sleep(60)


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Serverless platform for third-party app integrations with advanced security",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    openapi_url="/openapi.json" if not settings.is_production else None,
    lifespan=lifespan,
)

# ============================================
# Security Middleware (Order matters!)
# ============================================

# 1. WAF - Block malicious traffic first
app.add_middleware(WAFMiddleware)

# 2. Bot Detection - Identify and handle bots
app.add_middleware(BotDetectionMiddleware)

# 3. Security Headers (CSP, HSTS, etc.)
app.add_middleware(
    SecurityHeadersMiddleware,
    enable_hsts=settings.is_production,
    hsts_max_age=31536000,
    hsts_include_subdomains=True,
    hsts_preload=True,
)

# 4. Compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# 5. Edge Cache middleware
app.add_middleware(EdgeCacheMiddleware)

# 6. Request size limit
app.add_middleware(RequestSizeLimitMiddleware, max_size=10 * 1024 * 1024)

# 7. Distributed tracing
app.add_middleware(TracingMiddleware)

# 8. IP allowlist for admin endpoints
admin_allowlist = getattr(settings, 'ADMIN_IP_ALLOWLIST', None)
if admin_allowlist:
    app.add_middleware(
        IPAllowlistMiddleware,
        allowlist=admin_allowlist,
        paths=["/admin", "/api/v1/admin"]
    )

# 9. Trusted host middleware in production
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*.vercel.app", "*.sourcesage.co", "localhost", "sourcesage.co"]
    )

# 10. CORS middleware (must be last)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE", "PATCH", "OPTIONS"],
    allow_headers=[
        "*",
        "X-Request-ID",
        "X-Request-Signature",
        "X-CSRF-Token",
        "X-API-Key",
        "X-Session-ID",
        "X-Cache-Tag",
    ],
    expose_headers=[
        "X-Request-ID", 
        "X-RateLimit-Limit", 
        "X-RateLimit-Remaining",
        "X-Cache-Status",
        "X-Cache-Hit",
    ],
)


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add unique request ID and collect metrics."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = str(process_time)
    
    # Record metrics for alerting
    await record_alert_metric("request_latency", process_time * 1000)  # ms
    
    return response


@app.middleware("http")
async def record_request_metrics(request: Request, call_next):
    """Record request metrics for analytics and alerting."""
    response = await call_next(request)
    
    # Record status code for error rate calculation
    if response.status_code >= 500:
        await record_alert_metric("error_count", 1)
    
    # Record request count
    await record_alert_metric("request_count", 1)
    
    return response


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler with request ID."""
    request_id = getattr(request.state, "request_id", "unknown")
    
    logger.error(
        "Unhandled exception",
        error=str(exc),
        error_type=type(exc).__name__,
        request_id=request_id,
        path=request.url.path,
    )
    
    # Record error metric
    await record_alert_metric("error_count", 1)
    
    if settings.is_production:
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "request_id": request_id,
            }
        )
    else:
        return JSONResponse(
            status_code=500,
            content={
                "error": str(exc),
                "error_type": type(exc).__name__,
                "request_id": request_id,
            }
        )


# ============================================
# Health Check Endpoints
# ============================================

@app.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": HealthStatus.HEALTHY.value,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/health/live")
async def liveness_check():
    """Kubernetes liveness probe."""
    return await health_checker.check_liveness()


@app.get("/health/ready")
async def readiness_check():
    """Kubernetes readiness probe."""
    check = await health_checker.check_readiness()
    
    if check["status"] != HealthStatus.HEALTHY.value:
        return JSONResponse(status_code=503, content=check)
    
    return check


@app.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with all dependencies."""
    result = await health_checker.run_checks()
    
    status_code = 200
    if result["status"] == HealthStatus.UNHEALTHY.value:
        status_code = 503
    elif result["status"] == HealthStatus.DEGRADED.value:
        status_code = 200
    
    return JSONResponse(status_code=status_code, content=result)


# ============================================
# Security Status Endpoints
# ============================================

@app.get("/security/status")
async def security_status():
    """Get current security status."""
    waf = get_waf_engine()
    bot_detection = get_bot_engine()
    
    return {
        "waf": waf.get_stats(),
        "bot_detection": bot_detection.get_stats(),
        "timestamp": datetime.utcnow().isoformat(),
    }


@app.get("/security/blocked-ips")
async def get_blocked_ips():
    """Get list of blocked IPs (admin only)."""
    waf = get_waf_engine()
    return {
        "blocked_ips": list(waf.blocked_ips),
        "count": len(waf.blocked_ips),
    }


@app.post("/security/unblock-ip/{ip}")
async def unblock_ip(ip: str):
    """Unblock an IP address (admin only)."""
    waf = get_waf_engine()
    success = waf.unblock_ip(ip)
    return {"success": success, "ip": ip}


# ============================================
# Cache Management Endpoints
# ============================================

@app.get("/cache/status")
async def cache_status():
    """Get cache status."""
    cache_manager = get_cache_manager()
    return cache_manager.get_stats()


@app.post("/cache/invalidate/{tag}")
async def invalidate_cache_tag(tag: str):
    """Invalidate cache by tag (admin only)."""
    cache_manager = get_cache_manager()
    urls = cache_manager.invalidate_by_tag(tag)
    return {"invalidated_urls": urls, "count": len(urls)}


@app.post("/cache/invalidate-app/{app_slug}")
async def invalidate_app_cache(app_slug: str):
    """Invalidate cache for specific app (admin only)."""
    from app.core.edge_cache import invalidate_app_cache
    urls = invalidate_app_cache(app_slug)
    return {"invalidated_urls": urls, "count": len(urls)}


# ============================================
# Alerting Endpoints
# ============================================

@app.get("/alerts/active")
async def get_active_alerts():
    """Get active alerts."""
    alerting = get_alerting()
    alerts = alerting.get_active_alerts()
    return {
        "alerts": [
            {
                "id": a.id,
                "rule_name": a.rule_name,
                "severity": a.severity.value,
                "message": a.message,
                "timestamp": a.timestamp.isoformat(),
            }
            for a in alerts
        ],
        "count": len(alerts),
    }


@app.get("/alerts/stats")
async def get_alert_stats():
    """Get alerting statistics."""
    alerting = get_alerting()
    return alerting.get_stats()


# ============================================
# Remediation Endpoints
# ============================================

@app.get("/remediation/stats")
async def get_remediation_stats():
    """Get remediation statistics."""
    remediation = get_remediation()
    return remediation.get_stats()


@app.get("/remediation/pending")
async def get_pending_remediations():
    """Get remediations awaiting approval."""
    remediation = get_remediation()
    pending = remediation.get_pending_approvals()
    return {
        "pending": [
            {
                "id": p.id,
                "rule_name": p.rule_name,
                "action": p.action.value,
                "triggered_by": p.triggered_by,
            }
            for p in pending
        ],
        "count": len(pending),
    }


# ============================================
# Root Endpoint
# ============================================

@app.get("/")
async def root():
    """API root with basic info."""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "docs": "/docs" if not settings.is_production else None,
        "health": "/health",
        "features": {
            "waf": True,
            "bot_detection": True,
            "edge_cache": True,
            "alerting": True,
            "auto_remediation": True,
            "tracing": True,
            "batch_operations": True,
            "ip_allowlist": bool(admin_allowlist),
            "search_autocomplete": True,
            "app_ratings": True,
            "bulk_operations": True,
            "webhook_delivery": True,
            "csp_headers": True,
            "search_analytics": True,
            "user_feedback": True,
        },
    }


# Include routers
app.include_router(marketplace.router)
app.include_router(admin.router)
app.include_router(batch.router)
app.include_router(enhanced.router)
app.include_router(analytics.router)


# ============================================
# Metrics Endpoint
# ============================================

@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics endpoint."""
    from app.core.monitoring import generate_prometheus_metrics
    
    metrics_content = await generate_prometheus_metrics()
    return Response(
        content=metrics_content,
        media_type="text/plain"
    )


# ============================================
# Serverless Handler
# ============================================

handler = Mangum(app)
