"""Webhook schemas for app events."""
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, HttpUrl


class WebhookEventType:
    """Webhook event types."""
    APP_CREATED = "app.created"
    APP_UPDATED = "app.updated"
    APP_PUBLISHED = "app.published"
    APP_UNPUBLISHED = "app.unpublished"
    APP_INSTALLED = "app.installed"
    APP_UNINSTALLED = "app.uninstalled"
    REVIEW_CREATED = "review.created"
    REVIEW_UPDATED = "review.updated"


class WebhookCreate(BaseModel):
    """Schema for creating a webhook."""
    url: HttpUrl
    events: list[str] = Field(..., min_length=1)
    secret: Optional[str] = Field(None, min_length=16)
    description: Optional[str] = Field(None, max_length=200)
    is_active: bool = True


class WebhookUpdate(BaseModel):
    """Schema for updating a webhook."""
    url: Optional[HttpUrl] = None
    events: Optional[list[str]] = None
    secret: Optional[str] = Field(None, min_length=16)
    description: Optional[str] = Field(None, max_length=200)
    is_active: Optional[bool] = None


class Webhook(BaseModel):
    """Webhook model."""
    id: str
    url: str
    events: list[str]
    description: Optional[str] = None
    is_active: bool = True
    created_at: datetime
    updated_at: datetime
    last_triggered_at: Optional[datetime] = None
    failure_count: int = 0
    
    model_config = {"from_attributes": True}


class WebhookDelivery(BaseModel):
    """Webhook delivery record."""
    id: str
    webhook_id: str
    event_type: str
    payload: dict[str, Any]
    status: str  # pending, delivered, failed
    response_status_code: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    retry_count: int = 0
    created_at: datetime
    delivered_at: Optional[datetime] = None


class WebhookPayload(BaseModel):
    """Standard webhook payload."""
    event_type: str
    timestamp: datetime
    webhook_id: str
    data: dict[str, Any]
