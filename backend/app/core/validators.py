"""Request validation utilities."""
import re
from typing import Optional

from pydantic import validator, ValidationError


class ValidationMessages:
    """Standard validation error messages."""
    
    REQUIRED = "This field is required"
    INVALID_SLUG = "Slug must contain only lowercase letters, numbers, and hyphens"
    SLUG_TOO_LONG = "Slug must be 50 characters or less"
    INVALID_EMAIL = "Please enter a valid email address"
    INVALID_URL = "Please enter a valid URL"
    TOO_SHORT = "Must be at least {min_length} characters"
    TOO_LONG = "Must be {max_length} characters or less"
    INVALID_CHOICE = "Must be one of: {choices}"


def validate_slug(value: Optional[str]) -> Optional[str]:
    """Validate slug format."""
    if value is None:
        return value
    
    if len(value) > 50:
        raise ValueError(ValidationMessages.SLUG_TOO_LONG)
    
    if not re.match(r'^[a-z0-9-]+$', value):
        raise ValueError(ValidationMessages.INVALID_SLUG)
    
    return value


def validate_search_query(value: Optional[str]) -> Optional[str]:
    """Validate and sanitize search query."""
    if value is None:
        return value
    
    # Strip whitespace
    value = value.strip()
    
    # Limit length
    max_length = 100
    if len(value) > max_length:
        value = value[:max_length]
    
    # Remove potentially dangerous characters
    # Allow alphanumeric, spaces, and common punctuation
    value = re.sub(r'[^\x00-\x7F]', '', value)  # Remove non-ASCII
    
    return value if value else None


def validate_url(value: Optional[str]) -> Optional[str]:
    """Validate URL format."""
    if value is None:
        return value
    
    url_pattern = re.compile(
        r'^https?://'  # http:// or https://
        r'(?:(?:[A-Z0-9](?:[A-Z0-9-]{0,61}[A-Z0-9])?\.)+[A-Z]{2,6}\.?|'
        r'localhost|'
        r'\d{1,3}\.\d{1,3}\.\d{1,3}\.\d{1,3})'
        r'(?::\d+)?'
        r'(?:/?|[/?]\S+)$', re.IGNORECASE)
    
    if not url_pattern.match(value):
        raise ValueError(ValidationMessages.INVALID_URL)
    
    return value


def sanitize_html(value: str) -> str:
    """Remove HTML tags from string."""
    return re.sub(r'<[^>]+>', '', value)


def validate_pagination_params(
    page: int = 1,
    per_page: int = 12,
    max_per_page: int = 100
) -> tuple[int, int]:
    """Validate and normalize pagination parameters."""
    if page < 1:
        page = 1
    
    if per_page < 1:
        per_page = 12
    elif per_page > max_per_page:
        per_page = max_per_page
    
    return page, per_page
