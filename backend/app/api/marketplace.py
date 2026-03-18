"""Marketplace listing API - for browsing and discovering apps."""
from typing import Annotated
from datetime import datetime

from fastapi import APIRouter, Depends, Query, Request, HTTPException, Response, status, Path
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.schemas.marketplace import AppListResponse, AppDetail, CategoryList
from app.services.marketplace_service import MarketplaceService
from app.core.config import settings
from app.core.cache import get_cache, cache_key_analytics
from app.core.logging import get_logger, RequestLogger
from app.core.security import sanitize_search_query

logger = get_logger(__name__)
router = APIRouter(prefix="/marketplace", tags=["Marketplace"])

# Configure rate limiter with storage backend
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.rate_limit_storage_url,
    default_limits=[settings.rate_limit_default]
)

# Import install router
from app.api import install

# Include install endpoints
router.include_router(install.router)


# ... rest of marketplace.py unchanged ...


# ... rest of marketplace.py unchanged ...
