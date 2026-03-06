"""Analytics and telemetry schemas."""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field


class AppViewEvent(BaseModel):
    """App view event for analytics."""
    app_id: str
    app_slug: str
    timestamp: datetime
    user_agent: Optional[str] = None
    client_ip: Optional[str] = None
    user_id: Optional[str] = None
    referrer: Optional[str] = None


class AppInstallEvent(BaseModel):
    """App install event for analytics."""
    app_id: str
    app_slug: str
    user_id: str
    timestamp: datetime
    source: Optional[str] = None  # e.g., "marketplace", "direct", "referral"


class AppStats(BaseModel):
    """App statistics."""
    app_id: str
    app_slug: str
    views_24h: int = 0
    views_7d: int = 0
    views_30d: int = 0
    total_views: int = 0
    installs_24h: int = 0
    installs_7d: int = 0
    installs_30d: int = 0
    total_installs: int = 0
    uninstalls_30d: int = 0
    active_installs: int = 0
    updated_at: datetime


class GlobalStats(BaseModel):
    """Global marketplace statistics."""
    total_apps: int
    total_categories: int
    total_installs: int
    total_reviews: int
    avg_rating: float
    new_apps_30d: int
    popular_categories: list[dict[str, Any]]
    updated_at: datetime
