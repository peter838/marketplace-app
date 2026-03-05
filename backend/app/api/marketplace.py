"""Marketplace listing API - for browsing and discovering apps."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, HTTPException
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.schemas.marketplace import AppListResponse, AppDetail, CategoryList
from app.services.marketplace_service import MarketplaceService

router = APIRouter(prefix="/marketplace", tags=["Marketplace"])
limiter = Limiter(key_func=get_remote_address)


def get_marketplace_service():
    """Dependency to get marketplace service."""
    return MarketplaceService()


@router.get("/apps", response_model=AppListResponse)
@limiter.limit("100/minute")
async def list_apps(
    request: Request,
    page: Annotated[int, Query(ge=1)] = 1,
    per_page: Annotated[int, Query(ge=1, le=50)] = 12,
    category: str | None = None,
    search: str | None = None,
    sort_by: Annotated[str, Query(pattern=r"^(newest|top_rated|most_installed)$")] = "newest",
    service: MarketplaceService = Depends(get_marketplace_service),
) -> AppListResponse:
    """List published apps with filtering and pagination."""
    return await service.list_apps(
        page=page,
        per_page=per_page,
        category_slug=category,
        search=search,
        sort_by=sort_by,
    )


@router.get("/apps/{slug}", response_model=AppDetail)
@limiter.limit("100/minute")
async def get_app(
    request: Request,
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
) -> AppDetail:
    """Get detailed app information by slug."""
    try:
        return await service.get_app_by_slug_async(slug)
    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))


@router.get("/categories", response_model=CategoryList)
@limiter.limit("100/minute")
async def list_categories(
    request: Request,
    service: MarketplaceService = Depends(get_marketplace_service),
) -> CategoryList:
    """List all app categories with app counts."""
    return await service.list_categories()
