"""Marketplace schemas."""
from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, HttpUrl


class AppSummary(BaseModel):
    """App summary for listing page."""

    id: str
    name: str
    slug: str
    short_description: str
    developer_name: str
    category_name: str
    logo_url: HttpUrl | None = None
    average_rating: float = Field(0.0, ge=0.0, le=5.0)
    review_count: int = 0
    install_count: int = 0
    pricing_type: str = "free"

    model_config = {"from_attributes": True}


class AppDetail(AppSummary):
    """Full app details for detail page."""

    description: str | None = None
    website_url: HttpUrl | None = None
    key_features: list[str] = Field(default_factory=list)
    screenshots: list[HttpUrl] = Field(default_factory=list)
    demo_video_url: HttpUrl | None = None
    pricing_details: dict[str, Any] | None = None
    support_email: str | None = None
    documentation_url: HttpUrl | None = None
    created_at: datetime
    updated_at: datetime


class AppListResponse(BaseModel):
    """Paginated app list response."""

    items: list[AppSummary]
    total: int
    page: int
    per_page: int
    pages: int


class CategoryItem(BaseModel):
    """Category with app count."""

    id: str
    slug: str
    name: str
    description: str | None = None
    icon_url: HttpUrl | None = None
    app_count: int = 0

    model_config = {"from_attributes": True}


class CategoryList(BaseModel):
    """List of categories."""

    items: list[CategoryItem]
