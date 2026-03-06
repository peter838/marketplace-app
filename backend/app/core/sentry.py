"""Sentry configuration for backend with enhanced breadcrumbs."""
import sentry_sdk
from sentry_sdk.integrations.fastapi import FastApiIntegration
from sentry_sdk.integrations.starlette import StarletteIntegration
from sentry_sdk.integrations.logging import LoggingIntegration

from app.core.config import settings


def init_sentry():
    """Initialize Sentry SDK with all integrations."""
    if not settings.SENTRY_DSN:
        return
    
    # Configure logging integration
    sentry_logging = LoggingIntegration(
        level="INFO",        # Capture info and above as breadcrumbs
        event_level="ERROR"  # Send errors as events
    )
    
    sentry_sdk.init(
        dsn=settings.SENTRY_DSN,
        integrations=[
            StarletteIntegration(),
            FastApiIntegration(),
            sentry_logging,
        ],
        traces_sample_rate=settings.SENTRY_TRACES_SAMPLE_RATE,
        profiles_sample_rate=settings.SENTRY_PROFILES_SAMPLE_RATE,
        environment=settings.ENVIRONMENT,
        release=settings.VERSION,
        # Add request bodies to breadcrumbs (sanitized)
        send_default_pii=True,
        # Add custom tags
        _experiments={
            "profiles_sample_rate": settings.SENTRY_PROFILES_SAMPLE_RATE,
        },
    )
    
    # Set global tags
    sentry_sdk.set_tag("environment", settings.ENVIRONMENT)
    sentry_sdk.set_tag("service", "marketplace-api")


def add_breadcrumb(category: str, message: str, data: dict = None, level: str = "info"):
    """Add a breadcrumb to the current scope."""
    breadcrumb_data = {
        "category": category,
        "message": message,
        "level": level,
    }
    if data:
        breadcrumb_data["data"] = data
    
    sentry_sdk.add_breadcrumb(breadcrumb_data)


def set_user_context(user_id: str, email: str = None, role: str = None):
    """Set user context for Sentry events."""
    user_data = {"id": user_id}
    if email:
        user_data["email"] = email
    if role:
        user_data["role"] = role
    
    sentry_sdk.set_user(user_data)


def clear_user_context():
    """Clear user context."""
    sentry_sdk.set_user(None)


def capture_message(message: str, level: str = "info"):
    """Capture a message to Sentry."""
    sentry_sdk.capture_message(message, level=level)


def capture_exception(exception: Exception):
    """Capture an exception to Sentry."""
    sentry_sdk.capture_exception(exception)
