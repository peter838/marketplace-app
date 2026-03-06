"""
API Version 1 Router

All v1 endpoints are mounted here for backward compatibility.
"""
from fastapi import APIRouter

from app.api import marketplace, admin

# Create v1 router
v1_router = APIRouter(prefix="/v1")

# Include marketplace routes
v1_router.include_router(
    marketplace.router,
    prefix="/marketplace",
    tags=["marketplace"]
)

# Include admin routes (with auth)
v1_router.include_router(
    admin.router,
    prefix="/admin",
    tags=["admin"]
)
