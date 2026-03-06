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
from fastapi.responses import JSONResponse
from mangum import Mangum

from app.core.config import settings
from app.core.sentry import init_sentry
from app.core.logging import setup_logging, get_logger, RequestLogger
from app.core.health import health_checker, HealthStatus
from app.api import marketplace, admin

# Setup logging
setup_logging()
logger = get_logger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan handler."""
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
    ],
)


# Request logging middleware
@app.middleware("http")
async def logging_middleware(request: Request, call_next):
    """Log all requests with timing."""
    # Generate request ID
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    
    # Start timing
    start_time = time.time()
    
    # Log request
    request_logger = RequestLogger(logger, request_id)
    request_logger.info(
        "Request started",
        method=request.method,
        path=request.url.path,
        client_ip=request.client.host if request.client else None,
    )
    
    # Process request
    try:
        response = await call_next(request)
        
        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000
        
        # Add request ID to response
        response.headers["X-Request-ID"] = request_id
        
        # Log response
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
    
    # Security headers
    headers = {
        "X-Content-Type-Options": "nosniff",
        "X-Frame-Options": "DENY",
        "X-XSS-Protection": "1; mode=block",
        "Referrer-Policy": "strict-origin-when-cross-origin",
        "Permissions-Policy": "accelerometer=(), camera=(), geolocation=(), gyroscope=(), magnetometer=(), microphone=(), payment=(), usb=()",
        "Content-Security-Policy": "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data: https:; font-src 'self'; connect-src 'self' https://*.supabase.co;",
        "Strict-Transport-Security": "max-age=31536000; includeSubDomains" if settings.is_production else "",
    }
    
    for key, value in headers.items():
        if value:  # Only set non-empty headers
            response.headers[key] = value
    
    return response


# Rate limiting error handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle unhandled exceptions."""
    request_id = request.headers.get("X-Request-ID", "unknown")
    request_logger = RequestLogger(logger, request_id)
    
    # Log the error
    from app.core.logging import log_exception
    log_exception(request_logger, exc, context={
        "method": request.method,
        "path": request.url.path,
        "request_id": request_id,
    })
    
    # Return generic error in production
    if settings.is_production:
        return JSONResponse(
            status_code=500,
            content={
                "error": "Internal server error",
                "request_id": request_id,
            }
        )
    else:
        # Return detailed error in development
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
    check = await health_checker.check_liveness()
    return check


@app.get("/health/ready")
async def readiness_check():
    """Kubernetes readiness probe."""
    check = await health_checker.check_readiness()
    
    if check["status"] != HealthStatus.HEALTHY.value:
        return JSONResponse(
            status_code=503,
            content=check
        )
    
    return check


@app.get("/health/detailed")
async def detailed_health_check():
    """Detailed health check with all dependencies."""
    result = await health_checker.run_checks()
    
    status_code = 200
    if result["status"] == HealthStatus.UNHEALTHY.value:
        status_code = 503
    elif result["status"] == HealthStatus.DEGRADED.value:
        status_code = 200  # Still accept traffic
    
    return JSONResponse(
        status_code=status_code,
        content=result
    )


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


# Metrics endpoint (basic)
@app.get("/metrics")
async def metrics():
    """Prometheus-compatible metrics endpoint."""
    # This is a basic implementation
    # For production, use prometheus_client or similar
    return Response(
        content="# No metrics implemented yet",
        media_type="text/plain"
    )


# Vercel serverless handler
handler = Mangum(app)
