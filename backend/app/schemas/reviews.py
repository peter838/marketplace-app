"""App ratings and reviews schemas."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class ReviewCreate(BaseModel):
    """Schema for creating a review."""
    app_id: str
    rating: int = Field(..., ge=1, le=5)
    title: Optional[str] = Field(None, max_length=100)
    content: Optional[str] = Field(None, max_length=2000)
    
    
class ReviewUpdate(BaseModel):
    """Schema for updating a review."""
    rating: Optional[int] = Field(None, ge=1, le=5)
    title: Optional[str] = Field(None, max_length=100)
    content: Optional[str] = Field(None, max_length=2000)


class Review(BaseModel):
    """Review model."""
    id: str
    app_id: str
    user_id: str
    user_name: str
    rating: int
    title: Optional[str] = None
    content: Optional[str] = None
    helpful_count: int = 0
    is_verified: bool = False  # User has actually installed the app
    is_moderated: bool = False
    moderation_status: str = "pending"  # pending, approved, rejected
    created_at: datetime
    updated_at: datetime
    
    model_config = {"from_attributes": True}


class ReviewList(BaseModel):
    """Paginated reviews list."""
    items: list[Review]
    total: int
    page: int
    per_page: int
    pages: int
    avg_rating: float
    rating_distribution: dict[int, int]  # {1: count, 2: count, ..., 5: count}


class ReviewModerationAction(BaseModel):
    """Review moderation action."""
    review_id: str
    action: str = Field(..., pattern=r"^(approve|reject|feature)")
    reason: Optional[str] = Field(None, max_length=500)
    moderator_id: str
