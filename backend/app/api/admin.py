"""Admin API endpoints."""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status

from app.schemas.marketplace import AppCreate, AppUpdate, AppResponse
from app.services.marketplace_service import get_marketplace_service, MarketplaceService
from app.core.auth import require_admin

router = APIRouter(prefix="/admin", tags=["admin"])


@router.post("/apps", response_model=AppResponse, status_code=status.HTTP_201_CREATED)
async def create_app(
    app: AppCreate,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin)
):
    """Create a new app (admin only)."""
    result = service.create_app(app.model_dump())
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Failed to create app. Slug may already exist."
        )
    return result


@router.put("/apps/{slug}", response_model=AppResponse)
async def update_app(
    slug: str,
    app: AppUpdate,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin)
):
    """Update an existing app (admin only)."""
    result = service.update_app(slug, app.model_dump(exclude_unset=True))
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    return result


@router.delete("/apps/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_app(
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin)
):
    """Delete an app (admin only)."""
    success = service.delete_app(slug)
    if not success:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    return None


@router.patch("/apps/{slug}/publish", response_model=AppResponse)
async def publish_app(
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin)
):
    """Publish an app (admin only)."""
    result = service.update_app(slug, {"is_published": True})
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    return result


@router.patch("/apps/{slug}/unpublish", response_model=AppResponse)
async def unpublish_app(
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin)
):
    """Unpublish an app (admin only)."""
    result = service.update_app(slug, {"is_published": False})
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    return result
