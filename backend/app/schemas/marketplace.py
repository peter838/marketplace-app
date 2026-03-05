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


class AppCreate(BaseModel):
    """Schema for creating a new app."""
    name: str = Field(..., min_length=1, max_length=100)
    slug: str = Field(..., min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")
    short_description: str = Field(..., min_length=10, max_length=200)
    description: str | None = Field(None, max_length=5000)
    developer_name: str = Field(..., min_length=1, max_length=100)
    category_id: str
    logo_url: HttpUrl | None = None
    website_url: HttpUrl | None = None
    key_features: list[str] = Field(default_factory=list)
    screenshots: list[HttpUrl] = Field(default_factory=list)
    demo_video_url: HttpUrl | None = None
    pricing_type: str = "free"
    pricing_details: dict[str, Any] | None = None
    support_email: str | None = Field(None, max_length=100)
    documentation_url: HttpUrl | None = None


class AppUpdate(BaseModel):
    """Schema for updating an existing app."""
    name: str | None = Field(None, min_length=1, max_length=100)
    short_description: str | None = Field(None, min_length=10, max_length=200)
    description: str | None = Field(None, max_length=5000)
    developer_name: str | None = Field(None, min_length=1, max_length=100)
    category_id: str | None = None
    logo_url: HttpUrl | None = None
    website_url: HttpUrl | None = None
    key_features: list[str] | None = None
    screenshots: list[HttpUrl] | None = None
    demo_video_url: HttpUrl | None = None
    pricing_type: str | None = None
    pricing_details: dict[str, Any] | None = None
    support_email: str | None = Field(None, max_length=100)
    documentation_url: HttpUrl | None = None
    is_published: bool | None = None


class AppResponse(AppDetail):
    """App response schema (includes admin fields)."""
    is_published: bool
