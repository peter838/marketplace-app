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
from app.core.middleware import (
    SecurityHeadersMiddleware,
    APILoggingMiddleware,
    RateLimitInfoMiddleware,
)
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
    
    # Health check startup
    await health_checker.startup()
    
    yield
    
    # Shutdown
    logger.info("Application shutting down")
    await health_checker.shutdown()


app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION,
    description="Serverless platform for third-party app integrations",
    docs_url="/docs" if not settings.is_production else None,
    redoc_url="/redoc" if not settings.is_production else None,
    openapi_url="/openapi.json" if not settings.is_production else None,
    lifespan=lifespan,
)

# Add middleware in order (first added = first executed)
# Security headers first
app.add_middleware(SecurityHeadersMiddleware)

# Rate limit info
app.add_middleware(RateLimitInfoMiddleware)

# API logging
app.add_middleware(APILoggingMiddleware)

# Compression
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
        "X-RateLimit-Limit",
        "X-RateLimit-Remaining",
    ],
)


# Request ID middleware
@app.middleware("http")
async def request_id_middleware(request: Request, call_next):
    """Add request ID to all requests."""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    request.state.request_id = request_id
    
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response


# Timing middleware
@app.middleware("http")
async def timing_middleware(request: Request, call_next):
    """Add response time header."""
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    response.headers["X-Response-Time"] = f"{duration:.3f}s"
    return response


# Include routers
app.include_router(
    marketplace.router,
    prefix="/api/v1/marketplace",
    tags=["marketplace"],
    responses={404: {"description": "Not found"}},
)

app.include_router(
    admin.router,
    prefix="/api/v1/admin",
    tags=["admin"],
    responses={403: {"description": "Forbidden"}},
)


# Health check endpoints (no prefix for Vercel)
@app.get("/health", tags=["health"])
async def health_check():
    """Basic health check endpoint."""
    return {
        "status": "healthy",
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
    }


@app.get("/health/live", tags=["health"])
async def liveness_check():
    """Kubernetes liveness probe."""
    return {"status": "alive"}


@app.get("/health/ready", tags=["health"])
async def readiness_check():
    """Kubernetes readiness probe."""
    is_ready = await health_checker.is_ready()
    if is_ready:
        return {"status": "ready"}
    return JSONResponse(
        status_code=503,
        content={"status": "not ready"},
    )


@app.get("/health/detailed", tags=["health"])
async def detailed_health_check():
    """Detailed health check with component status."""
    status = await health_checker.get_detailed_status()
    return status


# Root endpoint
@app.get("/", tags=["root"])
async def root():
    """Root endpoint with API information."""
    return {
        "name": settings.PROJECT_NAME,
        "version": settings.VERSION,
        "environment": settings.ENVIRONMENT,
        "docs": "/docs" if not settings.is_production else None,
        "health": "/health",
    }


# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Handle all unhandled exceptions."""
    logger.error(
        "Unhandled exception",
        error=str(exc),
        path=request.url.path,
        request_id=getattr(request.state, "request_id", "unknown"),
    )
    
    # Report to Sentry
    sentry_sdk.capture_exception(exc)
    
    return JSONResponse(
        status_code=500,
        content={
            "error": "Internal server error",
            "request_id": getattr(request.state, "request_id", "unknown"),
        },
    )


# Lambda handler for Vercel
handler = Mangum(app, lifespan="off")
