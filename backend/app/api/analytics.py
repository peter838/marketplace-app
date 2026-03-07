"""
Analytics API endpoints for search tracking and user feedback.

Provides endpoints for:
- Tracking search queries and clicks
- Submitting user feedback
- Retrieving analytics data (admin only)
"""
from typing import Optional
from datetime import datetime

from fastapi import APIRouter, Depends, Request, HTTPException, status
from pydantic import BaseModel, Field, field_validator

from app.services.analytics_service import AnalyticsService, get_analytics_service
from app.core.logging import get_logger
from app.core.security import sanitize_search_query

logger = get_logger(__name__)
router = APIRouter(prefix="/analytics", tags=["analytics"])


# ============== Request/Response Schemas ==============

class SearchTrackRequest(BaseModel):
    """Request to track a search query."""
    query: str = Field(..., min_length=1, max_length=200)
    filters: dict = Field(default_factory=dict)
    results_count: int = Field(..., ge=0)
    response_time_ms: Optional[int] = Field(None, ge=0)
    
    @field_validator("query")
    @classmethod
    def sanitize_query(cls, v: str) -> str:
        """Sanitize search query."""
        return sanitize_search_query(v) or v


class SearchClickRequest(BaseModel):
    """Request to track a search result click."""
    query: str = Field(..., min_length=1, max_length=200)
    app_id: str = Field(..., min_length=1, max_length=100)
    position: int = Field(..., ge=1)


class FeedbackSubmitRequest(BaseModel):
    """Request to submit user feedback."""
    feedback_type: str = Field(..., pattern=r"^(bug|feature|general|other)$")
    content: str = Field(..., min_length=10, max_length=5000)
    rating: Optional[int] = Field(None, ge=1, le=5)
    page_url: Optional[str] = Field(None, max_length=500)
    
    @field_validator("content")
    @classmethod
    def sanitize_content(cls, v: str) -> str:
        """Basic content sanitization."""
        # Remove potential HTML/script tags
        import re
        v = re.sub(r'<script[^>]*>.*?</script>', '', v, flags=re.IGNORECASE | re.DOTALL)
        v = re.sub(r'<[^>]+?>', '', v)  # Remove HTML tags
        return v.strip()


class FeedbackResponse(BaseModel):
    """Response after submitting feedback."""
    success: bool
    message: str
    feedback_id: Optional[str] = None


class SearchAnalyticsResponse(BaseModel):
    """Search analytics data response."""
    period_days: int
    total_searches: int
    unique_queries: int
    average_results_count: float
    top_queries: list[dict]
    filter_usage: dict[str, int]
    zero_results_queries: list[dict]
    generated_at: str


class FeedbackStatsResponse(BaseModel):
    """Feedback statistics response."""
    period_days: int
    total_feedback: int
    average_rating: float
    by_type: dict[str, int]
    by_status: dict[str, int]
    rating_distribution: dict[str, int]


class TrendingSearchItem(BaseModel):
    """Trending search item."""
    query: str
    count: int


# ============== Helper Functions ==============

def get_session_id(request: Request) -> Optional[str]:
    """Extract or generate session ID from request."""
    # Try to get from header
    session_id = request.headers.get("X-Session-ID")
    if session_id:
        return session_id
    
    # Generate from IP + User-Agent hash (anonymous)
    import hashlib
    ip = request.client.host if request.client else "unknown"
    ua = request.headers.get("User-Agent", "")
    return hashlib.sha256(f"{ip}:{ua}".encode()).hexdigest()[:16]


def get_user_id(request: Request) -> Optional[str]:
    """Extract user ID from request if authenticated."""
    # TODO: Implement JWT token validation
    # For now, return None (anonymous)
    return None


# ============== Public Endpoints ==============

@router.post("/search/track", status_code=status.HTTP_204_NO_CONTENT)
async def track_search(
    request: Request,
    data: SearchTrackRequest,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Track a search query event.
    
    This endpoint is called by the frontend when a user performs a search.
    It records the query, filters used, and results count for analytics.
    """
    session_id = get_session_id(request)
    user_id = get_user_id(request)
    
    success = await service.track_search(
        query=data.query,
        filters=data.filters,
        results_count=data.results_count,
        user_id=user_id,
        session_id=session_id,
        response_time_ms=data.response_time_ms,
    )
    
    if not success:
        logger.warning("Failed to track search", query=data.query)
    
    return None


@router.post("/search/click", status_code=status.HTTP_204_NO_CONTENT)
async def track_search_click(
    request: Request,
    data: SearchClickRequest,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Track when a user clicks on a search result.
    
    This helps understand which results are most relevant for specific queries.
    """
    session_id = get_session_id(request)
    user_id = get_user_id(request)
    
    success = await service.track_search_result_click(
        query=data.query,
        app_id=data.app_id,
        position=data.position,
        user_id=user_id,
        session_id=session_id,
    )
    
    if not success:
        logger.warning("Failed to track search click", query=data.query, app_id=data.app_id)
    
    return None


@router.post("/feedback", response_model=FeedbackResponse)
async def submit_feedback(
    request: Request,
    data: FeedbackSubmitRequest,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Submit user feedback.
    
    Users can submit feedback about bugs, feature requests, or general comments.
    Optional rating (1-5) can be included.
    """
    user_id = get_user_id(request)
    
    success = await service.submit_feedback(
        feedback_type=data.feedback_type,
        content=data.content,
        rating=data.rating,
        page_url=data.page_url,
        user_id=user_id,
        metadata={
            "user_agent": request.headers.get("User-Agent"),
            "ip_hash": get_session_id(request),  # Anonymous identifier
        },
    )
    
    if success:
        return FeedbackResponse(
            success=True,
            message="Thank you for your feedback!",
        )
    else:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to submit feedback. Please try again later.",
        )


@router.get("/trending", response_model=list[TrendingSearchItem])
async def get_trending_searches(
    limit: int = 10,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Get trending search queries.
    
    Returns the most popular search queries from the last hour.
    """
    trending = await service.get_trending_searches(limit=limit)
    return [TrendingSearchItem(**item) for item in trending]


# ============== Admin Endpoints ==============

@router.get("/admin/search", response_model=SearchAnalyticsResponse)
async def get_search_analytics(
    days: int = 30,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Get comprehensive search analytics (admin only).
    
    Requires admin authentication.
    """
    # TODO: Add admin authentication
    # if not is_admin(request):
    #     raise HTTPException(status_code=403, detail="Admin access required")
    
    analytics = await service.get_search_analytics(days=days)
    return SearchAnalyticsResponse(**analytics)


@router.get("/admin/feedback", response_model=FeedbackStatsResponse)
async def get_feedback_stats(
    days: int = 30,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Get feedback statistics (admin only).
    
    Requires admin authentication.
    """
    # TODO: Add admin authentication
    
    stats = await service.get_feedback_stats(days=days)
    return FeedbackStatsResponse(**stats)


@router.get("/admin/feedback/recent")
async def get_recent_feedback(
    limit: int = 50,
    status: Optional[str] = None,
    service: AnalyticsService = Depends(get_analytics_service),
):
    """
    Get recent feedback items (admin only).
    
    Query parameters:
    - limit: Maximum number of items (default: 50)
    - status: Filter by status (new, reviewed, resolved)
    """
    # TODO: Add admin authentication and implement
    # This would fetch from the database with pagination
    return {"message": "Not implemented yet", "limit": limit, "status": status}
