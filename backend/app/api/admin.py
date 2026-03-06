"""Admin API endpoints with enhanced security."""
from typing import List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, Header, Request
from pydantic import ValidationError

from app.schemas.marketplace import AppCreate, AppUpdate, AppResponse
from app.services.marketplace_service import get_marketplace_service, MarketplaceService
from app.core.auth import require_admin, verify_admin_signature
from app.core.config import settings
from app.core.logging import get_logger, RequestLogger
from app.core.security import sanitize_html, generate_secure_id, request_signer

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["admin"])


def get_request_logger(request: Request) -> RequestLogger:
    """Get request logger with request ID."""
    request_id = request.headers.get("X-Request-ID", generate_secure_id(8))
    return RequestLogger(logger, request_id)


def sanitize_app_data(data: dict) -> dict:
    """Sanitize app data to prevent XSS."""
    # Sanitize HTML fields
    html_fields = ["description", "short_description"]
    for field in html_fields:
        if field in data and data[field] is not None:
            # Allow some HTML in description, sanitize others
            if field == "description":
                data[field] = sanitize_html(data[field])
            else:
                # Plain text only for short description
                data[field] = sanitize_html(data[field], allowed_tags=[])
    
    return data


@router.post("/apps", response_model=AppResponse, status_code=status.HTTP_201_CREATED)
async def create_app(
    request: Request,
    app: AppCreate,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin),
    x_request_signature: Optional[str] = Header(None, alias="X-Request-Signature"),
):
    """
    Create a new app (admin only).
    
    Optional: Include X-Request-Signature header for additional request signing verification.
    """
    request_logger = get_request_logger(request)
    
    # Log admin action
    request_logger.info(
        "Admin creating app",
        admin_user=admin_user.get("sub"),
        app_name=app.name,
        app_slug=app.slug,
    )
    
    # Verify request signature if provided
    if x_request_signature:
        payload = f"create:{app.slug}:{app.name}"
        if not request_signer.verify_signature(payload, x_request_signature, max_age=60):
            request_logger.log_security_event(
                "invalid_signature",
                "Request signature verification failed",
                severity="high",
                admin_user=admin_user.get("sub"),
                app_slug=app.slug
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid request signature"
            )
    
    try:
        # Sanitize input
        app_data = sanitize_app_data(app.model_dump())
        
        # Add metadata
        app_data["created_at"] = datetime.now(timezone.utc).isoformat()
        app_data["updated_at"] = app_data["created_at"]
        app_data["created_by"] = admin_user.get("sub")
        
        result = service.create_app(app_data)
        
        if result is None:
            request_logger.warning("App creation failed - duplicate slug", slug=app.slug)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Failed to create app. Slug may already exist."
            )
        
        request_logger.info("App created successfully", slug=app.slug, app_id=result.get("id"))
        return result
    except ValidationError as e:
        request_logger.warning("Validation error", errors=e.errors())
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=e.errors()
        )
    except Exception as e:
        request_logger.error("Failed to create app", error=str(e), slug=app.slug)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to create app"
        )


@router.put("/apps/{slug}", response_model=AppResponse)
async def update_app(
    request: Request,
    slug: str,
    app: AppUpdate,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin),
    x_request_signature: Optional[str] = Header(None, alias="X-Request-Signature"),
):
    """
    Update an existing app (admin only).
    
    Optional: Include X-Request-Signature header for additional request signing verification.
    """
    request_logger = get_request_logger(request)
    
    request_logger.info(
        "Admin updating app",
        admin_user=admin_user.get("sub"),
        app_slug=slug,
    )
    
    # Verify request signature if provided
    if x_request_signature:
        payload = f"update:{slug}"
        if not request_signer.verify_signature(payload, x_request_signature, max_age=60):
            request_logger.log_security_event(
                "invalid_signature",
                "Request signature verification failed",
                severity="high",
                admin_user=admin_user.get("sub"),
                app_slug=slug
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid request signature"
            )
    
    try:
        # Sanitize input
        app_data = sanitize_app_data(app.model_dump(exclude_unset=True))
        
        # Add metadata
        app_data["updated_at"] = datetime.now(timezone.utc).isoformat()
        app_data["updated_by"] = admin_user.get("sub")
        
        result = service.update_app(slug, app_data)
        
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"App with slug '{slug}' not found"
            )
        
        request_logger.info("App updated successfully", slug=slug)
        return result
    except HTTPException:
        raise
    except Exception as e:
        request_logger.error("Failed to update app", error=str(e), slug=slug)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to update app"
        )


@router.delete("/apps/{slug}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_app(
    request: Request,
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin),
    x_request_signature: Optional[str] = Header(None, alias="X-Request-Signature"),
):
    """
    Delete an app (admin only).
    
    **WARNING**: This action is irreversible.
    
    Optional: Include X-Request-Signature header for additional request signing verification.
    """
    request_logger = get_request_logger(request)
    
    request_logger.info(
        "Admin deleting app",
        admin_user=admin_user.get("sub"),
        app_slug=slug,
    )
    
    # Require signature for delete operations (stronger security)
    if settings.is_production and not x_request_signature:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Request signature required for delete operations"
        )
    
    if x_request_signature:
        payload = f"delete:{slug}"
        if not request_signer.verify_signature(payload, x_request_signature, max_age=60):
            request_logger.log_security_event(
                "invalid_signature",
                "Request signature verification failed for delete",
                severity="critical",
                admin_user=admin_user.get("sub"),
                app_slug=slug
            )
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Invalid request signature"
            )
    
    try:
        success = service.delete_app(slug)
        
        if not success:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"App with slug '{slug}' not found"
            )
        
        request_logger.info("App deleted successfully", slug=slug)
        return None
    except HTTPException:
        raise
    except Exception as e:
        request_logger.error("Failed to delete app", error=str(e), slug=slug)
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to delete app"
        )


@router.patch("/apps/{slug}/publish", response_model=AppResponse)
async def publish_app(
    request: Request,
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin),
):
    """Publish an app (admin only)."""
    request_logger = get_request_logger(request)
    request_logger.info("Admin publishing app", admin_user=admin_user.get("sub"), slug=slug)
    
    result = service.update_app(slug, {
        "is_published": True,
        "status": "approved",
        "published_at": datetime.now(timezone.utc).isoformat(),
        "published_by": admin_user.get("sub"),
    })
    
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    
    return result


@router.patch("/apps/{slug}/unpublish", response_model=AppResponse)
async def unpublish_app(
    request: Request,
    slug: str,
    service: MarketplaceService = Depends(get_marketplace_service),
    admin_user: dict = Depends(require_admin),
):
    """Unpublish an app (admin only)."""
    request_logger = get_request_logger(request)
    request_logger.info("Admin unpublishing app", admin_user=admin_user.get("sub"), slug=slug)
    
    result = service.update_app(slug, {
        "is_published": False,
        "status": "draft",
        "unpublished_at": datetime.now(timezone.utc).isoformat(),
        "unpublished_by": admin_user.get("sub"),
    })
    
    if result is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"App with slug '{slug}' not found"
        )
    
    return result


@router.post("/generate-signature")
async def generate_signature(
    request: Request,
    payload: dict,
    admin_user: dict = Depends(require_admin),
):
    """
    Generate a request signature for admin operations.
    
    This endpoint allows admins to generate signatures for use with
    other admin endpoints that require request signing.
    """
    request_logger = get_request_logger(request)
    request_logger.info("Admin generating signature", admin_user=admin_user.get("sub"))
    
    payload_str = payload.get("payload", "")
    if not payload_str:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Payload is required"
        )
    
    signature = request_signer.generate_signature(payload_str)
    
    return {
        "signature": signature,
        "payload": payload_str,
        "expires_in": 60  # seconds
    }
