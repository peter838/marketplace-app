"""
Enhanced API endpoints for new features.

This module provides endpoints for:
- Search autocomplete
- App ratings and reviews
- Bulk operations
- Webhook management
- Analytics
"""
from typing import Annotated, List, Optional
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status, BackgroundTasks
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.auth import require_admin, get_current_user
from app.core.logging import get_logger, RequestLogger
from app.core.advanced import (
    search_autocomplete,
    rating_manager,
    bulk_operation_manager,
    webhook_delivery_system,
    bot_detector,
    image_optimizer,
)
from app.core.advanced.app_ratings import ReviewStatus, ReviewSort
from app.core.advanced.bulk_operations import BulkOperationType

logger = get_logger(__name__)
router = APIRouter(prefix="/enhanced", tags=["Enhanced"])


# ============================================================================
# Search Autocomplete
# ============================================================================

class AutocompleteResponse(BaseModel):
    query: str
    suggestions: List[dict]
    trending: List[dict]


@router.get("/search/autocomplete", response_model=AutocompleteResponse)
async def search_autocomplete_endpoint(
    q: Annotated[str, Query(min_length=1, max_length=100)],
    category: Annotated[Optional[str], Query(max_length=50)] = None,
    limit: Annotated[int, Query(ge=1, le=20)] = 10,
):
    """
    Get search autocomplete suggestions.
    
    Returns suggestions based on prefix matching, fuzzy matching,
    and trending searches.
    """
    # Get suggestions
    suggestions = search_autocomplete.search(
        query=q,
        category=category,
        limit=limit,
    )
    
    # Get trending
    trending = search_autocomplete.get_trending(limit=5)
    
    return AutocompleteResponse(
        query=q,
        suggestions=[s.to_dict() for s in suggestions],
        trending=[t.to_dict() for t in trending],
    )


@router.post("/search/record")
async def record_search(
    request: Request,
    query: str,
    category: Optional[str] = None,
):
    """Record a search query for analytics."""
    search_autocomplete.record_search(query, category)
    return {"status": "recorded"}


# ============================================================================
# App Ratings and Reviews
# ============================================================================

class SubmitReviewRequest(BaseModel):
    rating: int = Field(..., ge=1, le=5)
    content: str = Field(..., min_length=10, max_length=5000)
    title: Optional[str] = Field(None, max_length=200)
    app_version: Optional[str] = None


class ReviewResponse(BaseModel):
    review_id: str
    rating: int
    content: str
    status: str
    helpful_count: int
    created_at: str


class RatingSummaryResponse(BaseModel):
    app_id: str
    average_rating: float
    total_reviews: int
    rating_distribution: dict
    verified_reviews: int


@router.get("/apps/{app_id}/reviews")
async def get_app_reviews(
    app_id: str,
    sort_by: ReviewSort = ReviewSort.NEWEST,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Get reviews for an app."""
    reviews = rating_manager.get_reviews(
        app_id=app_id,
        sort_by=sort_by,
        limit=limit,
        offset=offset,
    )
    
    return {
        "reviews": [r.to_dict() for r in reviews],
        "total": len(rating_manager._app_reviews.get(app_id, set())),
    }


@router.get("/apps/{app_id}/ratings", response_model=RatingSummaryResponse)
async def get_app_ratings(app_id: str):
    """Get rating summary for an app."""
    summary = rating_manager.get_rating_summary(app_id)
    return RatingSummaryResponse(**summary.to_dict())


@router.post("/apps/{app_id}/reviews", response_model=ReviewResponse)
async def submit_review(
    app_id: str,
    request: SubmitReviewRequest,
    current_user: dict = Depends(get_current_user),
):
    """Submit a review for an app."""
    # Check if user can review
    can_review, error = rating_manager.can_review(app_id, current_user["sub"])
    if not can_review:
        raise HTTPException(status_code=400, detail=error)
    
    # Submit review
    review, is_spam = rating_manager.submit_review(
        app_id=app_id,
        user_id=current_user["sub"],
        user_name=current_user.get("name", "Anonymous"),
        rating=request.rating,
        content=request.content,
        title=request.title,
        app_version=request.app_version,
    )
    
    return ReviewResponse(**review.to_dict())


@router.post("/reviews/{review_id}/helpful")
async def mark_review_helpful(
    review_id: str,
    helpful: bool = True,
    current_user: dict = Depends(get_current_user),
):
    """Mark a review as helpful or not helpful."""
    success = rating_manager.vote_helpful(
        review_id=review_id,
        user_id=current_user["sub"],
        helpful=helpful,
    )
    
    if not success:
        raise HTTPException(status_code=404, detail="Review not found")
    
    return {"status": "recorded"}


# ============================================================================
# Bulk Operations (Admin Only)
# ============================================================================

class BulkOperationRequest(BaseModel):
    operation_type: BulkOperationType
    items: List[dict]
    batch_size: Optional[int] = 100
    continue_on_error: bool = True


class BulkOperationStatusResponse(BaseModel):
    operation_id: str
    status: str
    progress: dict


@router.post("/admin/bulk-operations", response_model=BulkOperationStatusResponse)
async def create_bulk_operation(
    request: BulkOperationRequest,
    background_tasks: BackgroundTasks,
    admin_user: dict = Depends(require_admin),
):
    """
    Create a bulk operation (admin only).
    
    Supported operations:
    - create: Create multiple items
    - update: Update multiple items
    - delete: Delete multiple items
    - publish: Publish multiple apps
    - unpublish: Unpublish multiple apps
    """
    # Execute in background
    result = await bulk_operation_manager.execute(
        operation_type=request.operation_type,
        items=request.items,
        batch_size=request.batch_size,
        continue_on_error=request.continue_on_error,
        metadata={"initiated_by": admin_user["sub"]},
    )
    
    return BulkOperationStatusResponse(
        operation_id=result.operation_id,
        status=result.status.value,
        progress={
            "total": result.total_items,
            "successful": result.successful_items,
            "failed": result.failed_items,
        },
    )


@router.get("/admin/bulk-operations/{operation_id}")
async def get_bulk_operation_status(
    operation_id: str,
    admin_user: dict = Depends(require_admin),
):
    """Get detailed status of a bulk operation."""
    details = bulk_operation_manager.get_operation_details(operation_id)
    
    if not details:
        raise HTTPException(status_code=404, detail="Operation not found")
    
    return details


@router.get("/admin/bulk-operations")
async def list_bulk_operations(
    operation_type: Optional[BulkOperationType] = None,
    status: Optional[str] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    admin_user: dict = Depends(require_admin),
):
    """List bulk operations."""
    operations = bulk_operation_manager.list_operations(
        operation_type=operation_type,
        status=status,
        limit=limit,
    )
    
    return {"operations": operations}


# ============================================================================
# Webhook Management
# ============================================================================

class WebhookEndpointRequest(BaseModel):
    url: str
    events: List[str]
    metadata: Optional[dict] = None


class WebhookEndpointResponse(BaseModel):
    endpoint_id: str
    url: str
    events: List[str]
    secret: str
    is_active: bool


@router.post("/webhooks/endpoints", response_model=WebhookEndpointResponse)
async def register_webhook_endpoint(
    request: WebhookEndpointRequest,
    current_user: dict = Depends(get_current_user),
):
    """Register a new webhook endpoint."""
    endpoint = webhook_delivery_system.register_endpoint(
        url=request.url,
        events=request.events,
        metadata={
            **(request.metadata or {}),
            "created_by": current_user["sub"],
        },
    )
    
    return WebhookEndpointResponse(
        endpoint_id=endpoint.endpoint_id,
        url=endpoint.url,
        events=endpoint.events,
        secret=endpoint.secret,
        is_active=endpoint.is_active,
    )


@router.get("/webhooks/endpoints/{endpoint_id}/health")
async def get_webhook_health(
    endpoint_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get health status of a webhook endpoint."""
    health = webhook_delivery_system.get_endpoint_health(endpoint_id)
    
    if not health:
        raise HTTPException(status_code=404, detail="Endpoint not found")
    
    return health


@router.get("/webhooks/deliveries/{delivery_id}")
async def get_delivery_status(
    delivery_id: str,
    current_user: dict = Depends(get_current_user),
):
    """Get status of a webhook delivery."""
    status = webhook_delivery_system.get_delivery_status(delivery_id)
    
    if not status:
        raise HTTPException(status_code=404, detail="Delivery not found")
    
    return status


# ============================================================================
# Bot Detection
# ============================================================================

class BotDetectionResponse(BaseModel):
    risk_level: str
    confidence: float
    score: float
    requires_captcha: bool
    reason: str


@router.get("/security/bot-check")
async def check_bot(
    request: Request,
):
    """
    Check if the current request appears to be from a bot.
    
    This endpoint is used by the frontend to determine if CAPTCHA
    should be shown.
    """
    result = bot_detector.analyze(
        ip_address=request.client.host if request.client else "",
        user_agent=request.headers.get("user-agent", ""),
        headers=dict(request.headers),
        path=str(request.url.path),
        method=request.method,
    )
    
    return BotDetectionResponse(
        risk_level=result.risk_level.value,
        confidence=result.confidence,
        score=result.score,
        requires_captcha=result.requires_captcha,
        reason=result.reason,
    )


@router.post("/security/verify-captcha")
async def verify_captcha(
    token: str,
    request: Request,
):
    """Verify a CAPTCHA token."""
    is_valid = await bot_detector.verify_captcha(
        token=token,
        remote_ip=request.client.host if request.client else "",
    )
    
    return {"valid": is_valid}


# ============================================================================
# Analytics
# ============================================================================

@router.get("/analytics/apps/{app_id}")
async def get_app_analytics(
    app_id: str,
    admin_user: dict = Depends(require_admin),
):
    """Get analytics for an app (admin only)."""
    analytics = rating_manager.get_analytics(app_id)
    
    return analytics


@router.get("/analytics/search")
async def get_search_analytics(
    admin_user: dict = Depends(require_admin),
):
    """Get search analytics (admin only)."""
    stats = search_autocomplete.get_stats()
    trending = search_autocomplete.get_trending(limit=20)
    
    return {
        "stats": stats,
        "trending": [t.to_dict() for t in trending],
    }
