"""
Enhanced admin API with file upload support and better validation.
"""
from typing import Annotated, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.file_validation import (
    validate_app_icon,
    validate_app_screenshot,
    FileUploadException,
)
from app.core.api_responses import (
    success_response,
    error_response,
    ErrorCode,
    ValidationException,
    NotFoundException,
    UnauthorizedException,
)
from app.core.rate_limiter import get_rate_limiter
from app.core.logging import get_logger
from app.services.marketplace_service import MarketplaceService

logger = get_logger(__name__)
router = APIRouter(prefix="/admin", tags=["Admin"])
rate_limiter = get_rate_limiter()


def verify_admin_token(request: Request) -> bool:
    """Verify admin authentication token."""
    auth_header = request.headers.get("Authorization", "")
    
    if not auth_header.startswith("Bearer "):
        raise UnauthorizedException("Missing or invalid authorization header")
    
    token = auth_header[7:]  # Remove "Bearer "
    
    # In production, validate JWT token
    # For now, check against configured admin key
    if token != settings.ADMIN_API_KEY:
        raise UnauthorizedException("Invalid admin token")
    
    return True


@router.post("/apps/upload")
async def create_app_with_upload(
    request: Request,
    name: Annotated[str, Form(min_length=1, max_length=100)],
    slug: Annotated[str, Form(min_length=1, max_length=100)],
    short_description: Annotated[str, Form(min_length=10, max_length=500)],
    description: Optional[str] = Form(None),
    category_id: Annotated[str, Form()],
    pricing_type: Annotated[str, Form(pattern=r"^(free|paid|freemium)$")] = "free",
    website_url: Optional[str] = Form(None),
    support_email: Optional[str] = Form(None),
    documentation_url: Optional[str] = Form(None),
    icon: Optional[UploadFile] = File(None),
    screenshots: Optional[list[UploadFile]] = File(None),
    authenticated: bool = Depends(verify_admin_token),
):
    """
    Create a new app with icon and screenshot uploads.
    
    - **name**: App name (1-100 characters)
    - **slug**: URL-friendly identifier (1-100 characters, lowercase, hyphens)
    - **short_description**: Brief description (10-500 characters)
    - **description**: Full description (optional, supports Markdown)
    - **category_id**: Category UUID
    - **pricing_type**: free, paid, or freemium
    - **icon**: App icon image (PNG, JPEG, WebP, max 10MB)
    - **screenshots**: App screenshots (up to 10 images, max 10MB each)
    """
    # Rate limit uploads
    client_ip = request.client.host if request.client else "unknown"
    rate_result = await rate_limiter.check(client_ip, "upload")
    
    if not rate_result.allowed:
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail={
                "error": "Rate limit exceeded",
                "retry_after": rate_result.retry_after,
            },
            headers={"Retry-After": str(rate_result.retry_after)},
        )
    
    # Validate icon if provided
    icon_url = None
    if icon:
        icon_content = await icon.read()
        validation = validate_app_icon(icon_content, icon.filename)
        
        if not validation.is_valid:
            raise FileUploadException(
                message=validation.error_message,
                error_code=ErrorCode.INVALID_FILE_TYPE,
                details={
                    "filename": icon.filename,
                    "detected_type": validation.detected_mime_type,
                },
            )
        
        # TODO: Upload to storage (S3/Supabase Storage)
        # For now, store validation result
        icon_url = f"uploads/icons/{validation.sanitized_filename}"
        logger.info("Icon validated", filename=icon.filename, size=len(icon_content))
    
    # Validate screenshots if provided
    screenshot_urls = []
    if screenshots:
        if len(screenshots) > 10:
            raise ValidationException(
                message="Too many screenshots",
                field_errors={"screenshots": ["Maximum 10 screenshots allowed"]},
            )
        
        for screenshot in screenshots:
            screenshot_content = await screenshot.read()
            validation = validate_app_screenshot(screenshot_content, screenshot.filename)
            
            if not validation.is_valid:
                raise FileUploadException(
                    message=f"Invalid screenshot: {validation.error_message}",
                    error_code=ErrorCode.INVALID_FILE_TYPE,
                    details={"filename": screenshot.filename},
                )
            
            screenshot_urls.append(f"uploads/screenshots/{validation.sanitized_filename}")
            logger.info(
                "Screenshot validated",
                filename=screenshot.filename,
                size=len(screenshot_content),
            )
    
    # Create app data
    app_data = {
        "name": name,
        "slug": slug,
        "short_description": short_description,
        "description": description,
        "category_id": category_id,
        "pricing_type": pricing_type,
        "website_url": website_url,
        "support_email": support_email,
        "documentation_url": documentation_url,
        "logo_url": icon_url,
        "screenshots": screenshot_urls,
        "status": "pending",  # Requires approval
    }
    
    # TODO: Save to database
    logger.info("App creation request", name=name, slug=slug)
    
    return success_response(
        data={
            "id": "temp-id",  # Would be actual UUID
            "name": name,
            "slug": slug,
            "status": "pending",
            "icon_url": icon_url,
            "screenshots": screenshot_urls,
        },
        meta={
            "message": "App created successfully and pending approval",
        },
    )


@router.post("/apps/{slug}/icon")
async def upload_app_icon(
    request: Request,
    slug: str,
    icon: UploadFile = File(...),
    authenticated: bool = Depends(verify_admin_token),
):
    """Upload or update app icon."""
    # Validate icon
    icon_content = await icon.read()
    validation = validate_app_icon(icon_content, icon.filename)
    
    if not validation.is_valid:
        raise FileUploadException(
            message=validation.error_message,
            error_code=ErrorCode.INVALID_FILE_TYPE,
        )
    
    logger.info("App icon uploaded", slug=slug, filename=validation.sanitized_filename)
    
    return success_response(
        data={
            "slug": slug,
            "icon_url": f"uploads/icons/{validation.sanitized_filename}",
        },
        meta={
            "filename": validation.sanitized_filename,
            "size_bytes": validation.file_size_bytes,
            "mime_type": validation.detected_mime_type,
        },
    )


@router.post("/apps/{slug}/screenshots")
async def upload_app_screenshots(
    request: Request,
    slug: str,
    screenshots: list[UploadFile] = File(...),
    authenticated: bool = Depends(verify_admin_token),
):
    """Upload app screenshots."""
    if len(screenshots) > 10:
        raise ValidationException(
            message="Too many screenshots",
            field_errors={"screenshots": ["Maximum 10 screenshots allowed"]},
        )
    
    validated_screenshots = []
    
    for screenshot in screenshots:
        content = await screenshot.read()
        validation = validate_app_screenshot(content, screenshot.filename)
        
        if not validation.is_valid:
            raise FileUploadException(
                message=f"Invalid screenshot: {validation.error_message}",
                error_code=ErrorCode.INVALID_FILE_TYPE,
                details={"filename": screenshot.filename},
            )
        
        validated_screenshots.append({
            "filename": validation.sanitized_filename,
            "size_bytes": validation.file_size_bytes,
            "mime_type": validation.detected_mime_type,
        })
    
    logger.info(
        "App screenshots uploaded",
        slug=slug,
        count=len(validated_screenshots),
    )
    
    return success_response(
        data={
            "slug": slug,
            "screenshots": validated_screenshots,
        },
    )


@router.get("/upload/limits")
async def get_upload_limits(
    authenticated: bool = Depends(verify_admin_token),
):
    """Get current upload limits and restrictions."""
    from app.core.file_validation import (
        ALLOWED_IMAGE_TYPES,
        MAX_FILE_SIZES,
        FileType,
    )
    
    return success_response(
        data={
            "images": {
                "allowed_types": list(ALLOWED_IMAGE_TYPES),
                "max_size_mb": MAX_FILE_SIZES[FileType.IMAGE] / (1024 * 1024),
                "max_dimensions": {"width": 4096, "height": 4096},
            },
            "screenshots_per_app": 10,
            "rate_limit": {
                "requests_per_minute": 10,
                "description": "Upload rate limit per IP",
            },
        },
    )
