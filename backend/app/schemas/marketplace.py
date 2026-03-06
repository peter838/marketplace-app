"""Marketplace schemas with enhanced features."""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, HttpUrl, field_validator

from app.core.security import sanitize_html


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
    is_featured: bool = False
    featured_order: Optional[int] = None
    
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
    privacy_policy_url: HttpUrl | None = None
    terms_of_service_url: HttpUrl | None = None
    version: str = "1.0.0"
    min_platform_version: str | None = None
    max_platform_version: str | None = None
    required_permissions: list[str] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class AppListResponse(BaseModel):
    """Paginated app list response."""
    items: list[AppSummary]
    total: int
    page: int
    per_page: int
    pages: int
    featured: list[AppSummary] = Field(default_factory=list)


class CategoryItem(BaseModel):
    """Category with app count."""
    id: str
    slug: str
    name: str
    description: str | None = None
    icon_url: HttpUrl | None = None
    display_order: int = 0
    color: str | None = None  # Hex color for UI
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
    key_features: list[str] = Field(default_factory=list, max_length=10)
    screenshots: list[HttpUrl] = Field(default_factory=list, max_length=10)
    demo_video_url: HttpUrl | None = None
    pricing_type: str = Field(default="free", pattern=r"^(free|paid|freemium|subscription)$")
    pricing_details: dict[str, Any] | None = None
    support_email: str | None = Field(None, max_length=100)
    documentation_url: HttpUrl | None = None
    privacy_policy_url: HttpUrl | None = None
    terms_of_service_url: HttpUrl | None = None
    version: str = Field(default="1.0.0", max_length=20)
    min_platform_version: str | None = Field(None, max_length=20)
    max_platform_version: str | None = Field(None, max_length=20)
    required_permissions: list[str] = Field(default_factory=list)

    @field_validator("key_features")
    @classmethod
    def validate_key_features(cls, v: list[str]) -> list[str]:
        """Validate and clean key features."""
        return [f.strip() for f in v if f.strip()][:10]
    
    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize HTML in description."""
        if v is None:
            return None
        return sanitize_html(v)


class AppUpdate(BaseModel):
    """Schema for updating an existing app."""
    name: str | None = Field(None, min_length=1, max_length=100)
    short_description: str | None = Field(None, min_length=10, max_length=200)
    description: str | None = Field(None, max_length=5000)
    developer_name: str | None = Field(None, min_length=1, max_length=100)
    category_id: str | None = None
    logo_url: HttpUrl | None = None
    website_url: HttpUrl | None = None
    key_features: list[str] | None = Field(None, max_length=10)
    screenshots: list[HttpUrl] | None = Field(None, max_length=10)
    demo_video_url: HttpUrl | None = None
    pricing_type: str | None = Field(None, pattern=r"^(free|paid|freemium|subscription)$")
    pricing_details: dict[str, Any] | None = None
    support_email: str | None = Field(None, max_length=100)
    documentation_url: HttpUrl | None = None
    privacy_policy_url: HttpUrl | None = None
    terms_of_service_url: HttpUrl | None = None
    version: str | None = Field(None, max_length=20)
    min_platform_version: str | None = Field(None, max_length=20)
    max_platform_version: str | None = Field(None, max_length=20)
    required_permissions: list[str] | None = None
    is_published: bool | None = None
    is_featured: bool | None = None
    featured_order: int | None = None

    @field_validator("key_features")
    @classmethod
    def validate_key_features(cls, v: list[str] | None) -> list[str] | None:
        """Validate and clean key features."""
        if v is None:
            return None
        return [f.strip() for f in v if f.strip()][:10]
    
    @field_validator("description")
    @classmethod
    def sanitize_description(cls, v: str | None) -> str | None:
        """Sanitize HTML in description."""
        if v is None:
            return None
        return sanitize_html(v)


class AppResponse(AppDetail):
    """App response schema (includes admin fields)."""
    is_published: bool
    status: str = "draft"
    created_by: str | None = None
    updated_by: str | None = None


class AppInstallRequest(BaseModel):
    """Request to install an app."""
    app_id: str
    user_id: str
    workspace_id: Optional[str] = None
    settings: dict[str, Any] = Field(default_factory=dict)


class AppInstallResponse(BaseModel):
    """Response after app installation."""
    install_id: str
    app_id: str
    user_id: str
    status: str  # installed, pending, failed
    installed_at: datetime
    settings: dict[str, Any]


class FeaturedAppsResponse(BaseModel):
    """Response for featured apps."""
    items: list[AppSummary]
    rotation_interval_hours: int = 24
    updated_at: datetime
