"""
Marketplace Apps Platform - FastAPI Backend v2
Enhanced with security, performance, monitoring, and comprehensive platform features.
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
from app.core.monitoring import (
    get_metrics_collector,
    get_alert_manager,
    setup_default_alerts,
)
from app.core.webhooks import get_webhook_manager
from app.api import marketplace, admin, admin_dashboard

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
    )
    
    # Initialize Sentry
    init_sentry()
    
    # Set up default monitoring alerts
    setup_default_alerts()
    logger.info("Monitoring alerts configured")
    
    yield
    
    # Shutdown
    logger.info("Application shutting down - cleaning up resources")
    
    # Close webhook manager
    webhook_mgr = get_webhook_manager()
    await webhook_mgr.close()
    
    logger.info("Application shutdown complete")


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="SourceSage App Marketplace - Serverless platform for third-party app integrations",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    openapi_url="/openapi.json" if not settings.is_production else None,
    lifespan=lifespan,
)

# Add compression middleware
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add request size limit middleware
app.add_middleware(RequestSizeLimitMiddleware, max_size=10 * 1024 * 1024)

# Add trusted host middleware in production
if settings.is_production:
    app.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=["*.vercel.app", "*.sourcesage.co", "localhost", "127.0.0.1"]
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
        "X-Webhook-Signature",
    ],
    expose_headers=[
        "X-Total-Count",
        "X-Request-ID",
        "X-Cache-Status",
    ],
)


# Request logging and metrics middleware
@app.middleware("http")
async def logging_and_metrics_middleware(request: Request, call_next):
    """Log all requests with timing and collect metrics."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    start_time = time.time()
    
    request_logger = RequestLogger(logger, request_id)
    request.state.request_id = request_id
    request.state.request_logger = request_logger
    
    # Log request start
    request_logger.info(
        "Request started",
        method=request.method,
        path=request.url.path,
        query=str(request.query_params),
        client_ip=request.client.host if request.client else None,
    )
    
    try:
        response = await call_next(request)
        
        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000
        
        # Add request ID to response
        response.headers["X-Request-ID"] = request_id
        
        # Collect metrics
        collector = get_metrics_collector()
        collector.record(
            "request_duration_seconds",
            duration_ms / 1000,
            labels={
                "method": request.method,
                "path": request.url.path,
                "status": str(response.status_code),
            }
        )
        
        # Log response
        request_logger.info(
            "Request completed",
            status_code=response.status_code,
            duration_ms=round(duration_ms, 2),
        )
        
        # Check for slow requests
        if duration_ms > 1000:  # 1 second
            alert_mgr = get_alert_manager()
            alert_mgr.check_metric(
                "high_latency",
                duration_ms / 1000,
                context={"path": request.url.path, "method": request.method}
            )
        
        return response
        
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        
        # Log error
        request_logger.error(
            "Request failed",
            error=str(e),
            duration_ms=round(duration_ms, 2),
        )
        
        # Collect error metric
        collector = get_metrics_collector()
        collector.increment(
            "error_count",
            labels={
                "method": request.method,
                "path": request.url.path,
                "error_type": type(e).__name__,
            }
        )
        
        raise


# Security headers middleware
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    # Security headers
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
    
    # CSP header (customize based on your needs)
    csp = (
        "default-src 'self'; "
        "script-src 'self' 'unsafe-inline' 'unsafe-eval'; "
        "style-src 'self' 'unsafe-inline'; "
        "img-src 'self' data: https:; "
        "font-src 'self'; "
        "connect-src 'self' https://*.supabase.co https://*.sentry.io;"
    )
    response.headers["Content-Security-Policy"] = csp
    
    return response


# Include routers
app.include_router(marketplace.router, prefix="/api/v1")
app.include_router(admin.router, prefix="/api/v1")
app.include_router(admin_dashboard.router)  # Already has /admin/dashboard prefix


# Health check endpoints
@app.get("/health")
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": settings.VERSION,
    }


@app.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with component status."""
    from app.core.cache import get_cache
    from app.core.db_optimizer import get_connection_pool
    
    cache = get_cache()
    pool = get_connection_pool()
    
    return {
        "status": "healthy",
        "timestamp": time.time(),
        "version": settings.VERSION,
        "components": {
            "api": {"status": "healthy"},
            "cache": {"status": "healthy", **cache.get_stats()},
            "database_pool": pool.get_stats(),
        },
    }


@app.get("/")
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "documentation": "/docs" if not settings.is_production else None,
        "health": "/health",
    }


# Error handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Global exception handler with logging."""
    request_id = getattr(request.state, 'request_id', 'unknown')
    
    logger.error(
        f"Unhandled exception: {exc}",
        extra={
            "request_id": request_id,
            "path": request.url.path,
            "error": str(exc),
        },
        exc_info=True,
    )
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "request_id": request_id,
        },
    )


# Lambda handler for serverless deployment
handler = Mangum(app, lifespan="off")
