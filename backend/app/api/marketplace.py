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
    storage_uri=settings.RATE_LIMIT_STORAGE_URL,
    default_limits=[settings.RATE_LIMIT_DEFAULT]
)


def get_marketplace_service():
    """Dependency to get marketplace service."""
    return MarketplaceService()


async def track_app_view(app_id: str, request: Request):
    """Track app view for analytics."""
    if not settings.ENABLE_ANALYTICS:
        return
    
    try:
        cache = get_cache()
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        
        # Increment daily view counter
        view_key = f"analytics:views:{today}:{app_id}"
        # Note: This would need proper implementation with Redis INCR
        # For now, it's a placeholder for the analytics system
        logger.debug("App view tracked", app_id=app_id, client_ip=get_remote_address(request))
    except Exception as e:
        # Don't fail the request if analytics fails
        logger.warning("Failed to track app view", error=str(e), app_id=app_id)


@router.get("/apps", response_model=AppListResponse)
@limiter.limit("100/minute")
async def list_apps(
    request: Request,
    response: Response,
    page: Annotated[int, Query(ge=1, description="Page number")] = 1,
    per_page: Annotated[int, Query(ge=1, le=50, description="Items per page")] = 12,
    category: Annotated[str | None, Query(max_length=50, description="Category slug")] = None,
    search: Annotated[str | None, Query(max_length=100, description="Search query")] = None,
    sort_by: Annotated[str, Query(pattern=r"^(newest|top_rated|most_installed)$", description="Sort field")] = "newest",
    service: MarketplaceService = Depends(get_marketplace_service),
) -> AppListResponse:
    """
    List published apps with filtering and pagination.
    
    - **page**: Page number (1-based)
    - **per_page**: Number of items per page (1-50)
    - **category**: Filter by category slug
    - **search**: Search by name or description
    - **sort_by**: Sort by newest, top_rated, or most_installed
    """
    request_logger = RequestLogger(logger)
    
    # Sanitize search input
    if search:
        search = sanitize_search_query(search)
    
    try:
        result = await service.list_apps(
            page=page,
            per_page=per_page,
            category_slug=category,
            search=search,
            sort_by=sort_by,
        )
        
        # Set cache headers
        response.headers["Cache-Control"] = f"public, max-age={settings.CACHE_TTL_APPS}"
        response.headers["X-Total-Count"] = str(result.total)
        
        request_logger.info(
            "Apps listed",
            page=page,
            per_page=per_page,
            category=category,
            has_search=bool(search),
            total=result.total
        )
        
        return result
    except Exception as e:
        request_logger.error("Failed to list apps", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve apps"
        )


@router.get("/apps/{slug}", response_model=AppDetail)
@limiter.limit("100/minute")
async def get_app(
    request: Request,
    response: Response,
    slug: Annotated[str, Path(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")],
    service: MarketplaceService = Depends(get_marketplace_service),
) -> AppDetail:
    """
    Get detailed app information by slug.
    
    - **slug**: App slug (URL-friendly identifier)
    """
    request_logger = RequestLogger(logger)
    
    try:
        result = await service.get_app_by_slug_async(slug)
        
        # Track view
        await track_app_view(result.id, request)
        
        # Set cache headers
        response.headers["Cache-Control"] = f"public, max-age={settings.CACHE_TTL_APPS}"
        
        request_logger.info("App retrieved", slug=slug, app_id=result.id)
        
        return result
    except ValueError as e:
        request_logger.warning("App not found", slug=slug, error=str(e))
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        request_logger.error("Failed to get app", slug=slug, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve app"
        )


@router.get("/categories", response_model=CategoryList)
@limiter.limit("100/minute")
async def list_categories(
    request: Request,
    response: Response,
    service: MarketplaceService = Depends(get_marketplace_service),
) -> CategoryList:
    """List all app categories with app counts."""
    request_logger = RequestLogger(logger)
    
    try:
        result = await service.list_categories()
        
        # Set cache headers
        response.headers["Cache-Control"] = f"public, max-age={settings.CACHE_TTL_CATEGORIES}"
        
        request_logger.info("Categories listed", count=len(result.items))
        
        return result
    except Exception as e:
        request_logger.error("Failed to list categories", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve categories"
        )


# Analytics endpoints (if enabled)
if settings.ENABLE_ANALYTICS:
    @router.get("/apps/{slug}/stats")
    @limiter.limit("50/minute")
    async def get_app_stats(
        request: Request,
        slug: str,
        service: MarketplaceService = Depends(get_marketplace_service),
    ):
        """Get app statistics (views, installs)."""
        # This would integrate with analytics system
        return {
            "slug": slug,
            "views_24h": 0,  # Placeholder
            "installs_24h": 0,
            "total_installs": 0,
        }
