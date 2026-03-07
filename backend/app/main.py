"""
Marketplace Apps Platform - FastAPI Backend
Enhanced with security, performance, and monitoring features.
"""
import time
import uuid
from contextlib import asynccontextmanager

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
from app.api import marketplace, admin, batch, enhanced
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
    )
    
    # Initialize Sentry
    init_sentry()
    
    # Initialize distributed tracing
    init_tracing()
    
    # Initialize cache invalidator
    await cache_invalidator.start()
    
    # Start webhook delivery system
    asyncio.create_task(webhook_delivery_system.start())
    
    yield
    
    # Shutdown
    logger.info("Application shutting down")
    await cache_invalidator.stop()
    webhook_delivery_system.stop()
    await webhook_delivery_system.close()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Serverless platform for third-party app integrations",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    openapi_url="/openapi.json" if not settings.is_production else None,
    lifespan=lifespan,
)

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add request size limit middleware
app.add_middleware(RequestSizeLimitMiddleware, max_size=10 * 1024 * 1024)

# Add distributed tracing middleware
app.add_middleware(TracingMiddleware)

# Add IP allowlist middleware for admin endpoints (if configured)
admin_allowlist = getattr(settings, 'ADMIN_IP_ALLOWLIST', None)
if admin_allowlist:
    app.add_middleware(
        IPAllowlistMiddleware,
        allowlist=admin_allowlist,
        paths=["/admin", "/api/v1/admin"]
    )

# Add trusted host middleware in production
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*.vercel.app", "*.sourcesage.co", "localhost"]
    )

# CORS middleware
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
    ],
    expose_headers=["X-Request-ID", "X-RateLimit-Limit", "X-RateLimit-Remaining"],
)


@app.middleware("http")
async def add_security_headers(request: Request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    # Security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    # CSP in production
    if settings.is_production:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; "
            "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
            "style-src 'self' 'unsafe-inline'; "
            "img-src 'self' data: https:; "
            "font-src 'self'; "
            "connect-src 'self' https:;"
        )
    
    return response


@app.middleware("http")
async def add_request_id(request: Request, call_next):
    """Add unique request ID to all requests."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4()))
    request.state.request_id = request_id
    
    start_time = time.time()
    response = await call_next(request)
    process_time = time.time() - start_time
    
    response.headers["X-Request-ID"] = request_id
    response.headers["X-Process-Time"] = str(process_time)
    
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


# Health check endpoints
@app.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": HealthStatus.HEALTHY.value,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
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


# Root endpoint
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
            "tracing": True,
            "batch_operations": True,
            "ip_allowlist": bool(admin_allowlist),
            "search_autocomplete": True,
            "app_ratings": True,
            "bulk_operations": True,
            "webhook_delivery": True,
            "bot_detection": True,
            "image_optimization": True,
        },
    }


# Include routers
app.include_router(marketplace.router)
app.include_router(admin.router)
app.include_router(batch.router)
app
# Include enhanced router
app.include_router(enhanced.router)


# Metrics endpoint (Prometheus-compatible)
@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics endpoint."""
    from app.core.monitoring import generate_prometheus_metrics
    
    metrics_content = await generate_prometheus_metrics()
    return Response(
        content=metrics_content,
        media_type="text/plain"
    )


# Vercel serverless handler
handler = Mangum(app)
