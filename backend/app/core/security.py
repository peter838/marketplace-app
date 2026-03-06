"""Security utilities - request signing, CSRF protection, input sanitization."""
import hashlib
import hmac
import re
import secrets
import time
from datetime import datetime, timezone
from typing import Optional

import bleach
from itsdangerous import TimestampSigner, BadSignature, SignatureExpired

from app.core.config import settings


class RequestSigner:
    """HMAC-based request signing for admin operations."""
    
    def __init__(self, secret_key: str):
        self.secret_key = secret_key.encode("utf-8")
        self.signer = TimestampSigner(secret_key)
    
    def generate_signature(self, payload: str, timestamp: Optional[int] = None) -> str:
        ts = timestamp or int(time.time())
        message = f"{ts}:{payload}"
        signature = hmac.new(
            self.secret_key,
            message.encode("utf-8"),
            hashlib.sha256
        ).hexdigest()
        return f"{ts}:{signature}"
    
    def verify_signature(self, payload: str, signature: str, max_age: int = 300) -> bool:
        try:
            parts = signature.split(":")
            if len(parts) != 2:
                return False
            ts, sig = parts
            ts = int(ts)
            if abs(int(time.time()) - ts) > max_age:
                return False
            expected = self.generate_signature(payload, ts).split(":", 1)[1]
            return hmac.compare_digest(sig, expected)
        except (ValueError, IndexError):
            return False
    
    def sign_data(self, data: str) -> str:
        return self.signer.sign(data).decode("utf-8")
    
    def unsign_data(self, signed_data: str, max_age: int = 3600) -> Optional[str]:
        try:
            return self.signer.unsign(signed_data, max_age=max_age).decode("utf-8")
        except (BadSignature, SignatureExpired):
            return None


class CSRFProtection:
    TOKEN_LENGTH = 32
    TOKEN_HEADER = "X-CSRF-Token"
    SAFE_METHODS = {"GET", "HEAD", "OPTIONS", "TRACE"}
    
    def __init__(self, secret_key: str):
        self.signer = RequestSigner(secret_key)
    
    def generate_token(self, session_id: str) -> str:
        token = secrets.token_urlsafe(self.TOKEN_LENGTH)
        signed = self.signer.sign_data(f"{session_id}:{token}")
        return f"{token}:{signed}"
    
    def validate_token(self, token: str, session_id: str) -> bool:
        try:
            # Format: raw_token:signed_data
            # Split on first colon only
            parts = token.split(":", 1)
            if len(parts) != 2:
                return False
            raw_token, signed = parts
            unsigned = self.signer.unsign_data(signed, max_age=3600)
            if unsigned is None:
                return False
            expected_parts = unsigned.split(":", 1)
            if len(expected_parts) != 2:
                return False
            expected_session, expected_token = expected_parts
            return (
                secrets.compare_digest(expected_session, session_id) and
                secrets.compare_digest(expected_token, raw_token)
            )
        except (ValueError, IndexError):
            return False


def sanitize_html(text: Optional[str], allowed_tags: Optional[list] = None) -> Optional[str]:
    if text is None:
        return None
    if allowed_tags is None:
        allowed_tags = [
            "p", "br", "strong", "b", "em", "i", "u", "h1", "h2", "h3", "h4", "h5", "h6",
            "ul", "ol", "li", "a", "blockquote", "code", "pre"
        ]
    allowed_attributes = {"a": ["href", "title"], "*": ["class"]}
    if len(allowed_tags) == 0:
        return bleach.clean(text, tags=[], attributes={}, strip=True)
    return bleach.clean(text, tags=allowed_tags, attributes=allowed_attributes, strip=True)


def sanitize_search_query(query: Optional[str]) -> Optional[str]:
    if not query:
        return None
    max_length = 100
    if len(query) > max_length:
        query = query[:max_length]
    sql_patterns = [
        r'\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|UNION)\b',
        r'\b(OR|AND)\s+\d+\s*=\s*\d+',
        r'(--|#|/\*)',
        r';\s*$',
    ]
    sanitized = query
    for pattern in sql_patterns:
        sanitized = re.sub(pattern, '', sanitized, flags=re.IGNORECASE)
    sanitized = re.sub(r'<[^>]+>', '', sanitized)
    sanitized = re.sub(r'[\x00-\x1f\x7f-\x9f]', '', sanitized)
    return sanitized.strip() or None


def validate_slug(slug: str) -> bool:
    if not slug:
        return False
    pattern = r'^[a-z0-9-]+$'
    return bool(re.match(pattern, slug)) and len(slug) <= 100


def generate_secure_id(length: int = 16) -> str:
    return secrets.token_urlsafe(length)


request_signer = RequestSigner(settings.SECRET_KEY)
csrf_protection = CSRFProtection(settings.SECRET_KEY)
