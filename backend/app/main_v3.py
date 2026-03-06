"""
Marketplace Apps Platform - FastAPI Backend v3
Enhanced with comprehensive security, performance, and monitoring features.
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
from app.api import marketplace, admin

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
    
    yield
    
    # Shutdown
    logger.info("Application shutting down")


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
    ],
    expose_headers=[
        "X-Total-Count",
        "X-Request-ID",
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
        "X-RateLimit-Reset",
    ],
)


# Request logging middleware
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log all requests with timing."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    start_time = time.time()
    
    request_logger = RequestLogger(logger, request_id)
    request_logger.info(
        "Request started",
        method=request.method,
        path=request.url.path,
        client_ip=request.client.host if request.client else None,
    )
    
    try:
        response = await call_next(request)
        duration_ms = (time.time() - start_time) * 1000
        response.headers["X-Request-ID"] = request_id
        
        request_logger.log_request(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
            user_agent=request.headers.get("User-Agent"),
            client_ip=request.client.host if request.client else None,
        )
        
        return response
    except Exception as e:
        duration_ms = (time.time() - start_time) * 1000
        request_logger.log_request(
            method=request.method,
            path=request.url.path,
            status_code=500,
            duration_ms=duration_ms,
            user_agent=request.headers.get("User-Agent"),
            client_ip=request.client.host if request.client else None,
            error=str(e),
        )
        raise


# Security headers middleware
@app.middleware("http")
async def security_headers_middleware(request: Request, call_next):
    """Add security headers to all responses."""
    response = await call_next(request)
    
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self'; connect-src 'self' https://*.supabase.co;",
    }
    
    if settings.is_production:
        headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
    
    for key, value in headers.items():
        response.headers[key] = value
    
    return response


# Rate limit headers middleware
@app.middleware("http")
async def rate_limit_headers_middleware(request: Request, call_next):
    """Add rate limit headers to responses."""
    response = await call_next(request)
    
    # These would be populated by the actual rate limiter
    # For now, add placeholder headers
    response.headers["X-RateLimit-Limit"] = "100"
    response.headers["X-RateLimit-Remaining"] = "99"
    
    return response


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle unhandled exceptions."""
    request_id = request.headers.get("X-Request-ID", "unknown")
    request_logger = RequestLogger(logger, request_id)
    
    from app.core.logging import log_exception
    log_exception(request_logger, exc, context={
        "method": request.method,
        "path": request.url.path,
        "request_id": request_id,
    })
    
    if settings.is_production:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "Internal server error",
                },
                "request_id": request_id,
            }
        )
    else:
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": str(exc),
                    "type": type(exc).__name__,
                },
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
    }


# Include routers
app.include_router(marketplace.router)
app.include_router(admin.router)


# API version endpoint
@app.get("/api/v1/info")
async def api_info():
    """Get API information."""
    return {
        "version": "v1",
        "name": settings.PROJECT_NAME,
        "features": {
            "analytics": settings.ENABLE_ANALYTICS,
            "webhooks": settings.ENABLE_WEBHOOKS,
            "ratings": settings.ENABLE_RATINGS,
        },
    }


# Metrics endpoint (basic)
@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics endpoint."""
    return Response(
        content="# No metrics implemented yet",
        media_type="text/plain"
    )


# Vercel serverless handler
handler = Mangum(app)
