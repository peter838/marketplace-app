"""Security utilities - request signing, CSRF protection, input sanitization."""
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Optional, List

import bleach
from itsdangerous import TimestampSigner, BadSignature, SignatureExpired

try:
    from app.core.config import settings
except ImportError:
    # Fallback for test imports
    from pydantic_settings import BaseSettings
    from functools import lru_cache

    class Settings(BaseSettings):
        model_config = SettingsConfigDict(env_file=".env", case_sensitive=False)
        secret_key: str = "dev-secret-key"
        algorithm: str = "HS256"

    @lru_cache()
    def get_settings():
        return Settings()

    settings = get_settings()


def sanitize_html(text: Optional[str]) -> Optional[str]:
    """Sanitize HTML content to prevent XSS."""
    if text is None:
        return None
    return bleach.clean(
        text,
        tags=[],
        attributes=[],
        strip=True,
    )


def sanitize_search_query(query: Optional[str]) -> Optional[str]:
    """Sanitize search query to prevent SQL injection."""
    if query is None:
        return None
    # Remove special SQL characters
    return re.sub(r"[;&|*\\<>]", "", query or "")


def update_links(html: str, base_url: Optional[str] = None) -> str:
    """Update relative URLs in HTML to absolute URLs."""
    if base_url:
        from urllib.parse import urljoin
        base = base_url.rstrip("/")
        # Find all img/src, a/href, and script/src tags
        html = re.sub(
            r'<img\s+src="([^"]*)"',
            lambda m: f'<img src="{urljoin(base, m.group(1))}"',
            html,
            flags=re.IGNORECASE,
        )
        html = re.sub(
            r'<a\s+href="([^"]*)"',
            lambda m: f'<a href="{urljoin(base, m.group(1))}"',
            html,
            flags=re.IGNORECASE,
        )
        html = re.sub(
            r'<script\s+src="([^"]*)"',
            lambda m: f'<script src="{urljoin(base, m.group(1))}"',
            html,
            flags=re.IGNORECASE,
        )
    return html


def generate_signature(payload: str, secret: Optional[str] = None) -> str:
    """Generate HMAC signature for payload."""
    if secret is None:
        secret = settings.secret_key
    return hmac.new(
        secret.encode(),
        payload.encode(),
        hashlib.sha256,
    ).hexdigest()


def verify_signature(payload: str, signature: str, secret: Optional[str] = None) -> bool:
    """Verify HMAC signature for payload."""
    expected = generate_signature(payload, secret)
    return hmac.compare_digest(expected, signature)


def generate_csrf_token() -> str:
    """Generate CSRF token."""
    return secrets.token_urlsafe(32)


def verify_csrf_token(token: str, secret: Optional[str] = None) -> bool:
    """Verify CSRF token."""
    try:
        signer = TimestampSigner(secret or settings.secret_key)
        # Token is valid for 30 minutes
        signer.unsign(token, max_age=1800)
        return True
    except (BadSignature, SignatureExpired):
        return False
