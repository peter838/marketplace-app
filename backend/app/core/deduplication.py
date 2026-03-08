"""
Request Deduplication Middleware

Prevents duplicate submissions by tracking request fingerprints.
Uses Redis or in-memory cache for deduplication window.
"""
import hashlib
import json
import time
from typing import Optional, Dict, Any
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.cache import get_cache
from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestDeduplicationMiddleware(BaseHTTPMiddleware):
    """
    Middleware to prevent duplicate request submissions.
    
    Uses request fingerprinting (method + path + body hash + user identifier)
    to detect and reject duplicate requests within a time window.
    
    Features:
    - Configurable deduplication window (default: 60 seconds)
    - User-aware deduplication (different users can submit same data)
    - Idempotent request support via Idempotency-Key header
    - Configurable excluded paths (e.g., health checks)
    """
    
    DEFAULT_WINDOW = 60  # seconds
    EXCLUDED_PATHS = {"/health", "/live", "/ready", "/metrics"}
    IDEMPOTENCY_HEADER = "idempotency-key"
    
    def __init__(
        self,
        app,
        window: int = DEFAULT_WINDOW,
        excluded_paths: Optional[set] = None,
        cache_prefix: str = "dedup",
    ):
        super().__init__(app)
        self.window = window
        self.excluded_paths = excluded_paths or self.EXCLUDED_PATHS
        self.cache_prefix = cache_prefix
    
    async def dispatch(self, request: Request, call_next):
        # Skip excluded paths
        if request.url.path in self.excluded_paths:
            return await call_next(request)
        
        # Only deduplicate state-changing methods
        if request.method not in ("POST", "PUT", "PATCH", "DELETE"):
            return await call_next(request)
        
        # Generate request fingerprint
        fingerprint = await self._generate_fingerprint(request)
        cache_key = f"{self.cache_prefix}:{fingerprint}"
        
        # Check for idempotency key
        idempotency_key = request.headers.get(self.IDEMPOTENCY_HEADER)
        if idempotency_key:
            cache_key = f"{self.cache_prefix}:idempotency:{idempotency_key}"
        
        # Check cache for duplicate
        cache = get_cache()
        existing = await cache.get(cache_key)
        
        if existing:
            logger.info(
                "Duplicate request detected",
                path=request.url.path,
                method=request.method,
                fingerprint=fingerprint[:16],
            )
            return JSONResponse(
                status_code=409,
                content={
                    "error": "Duplicate request detected",
                    "message": "This request appears to be a duplicate. Please wait before retrying.",
                    "retry_after": self.window,
                },
                headers={"Retry-After": str(self.window)},
            )
        
        # Store fingerprint in cache
        await cache.set(
            cache_key,
            {
                "timestamp": time.time(),
                "path": request.url.path,
                "method": request.method,
            },
            ttl=self.window,
        )
        
        # Process request
        response = await call_next(request)
        
        # For idempotency keys, store the response for replay
        if idempotency_key and response.status_code < 500:
            # Note: In production, you'd want to cache the response body
            # This is simplified for the example
            pass
        
        return response
    
    async def _generate_fingerprint(self, request: Request) -> str:
        """Generate unique fingerprint for request."""
        # Get user identifier (if authenticated)
        user_id = self._get_user_id(request)
        
        # Build fingerprint components
        components = [
            request.method,
            str(request.url.path),
            user_id or "anonymous",
        ]
        
        # Add body hash for POST/PUT/PATCH
        if request.method in ("POST", "PUT", "PATCH"):
            try:
                body = await request.body()
                if body:
                    body_hash = hashlib.sha256(body).hexdigest()[:16]
                    components.append(body_hash)
            except Exception:
                pass
        
        # Generate hash
        fingerprint_data = "|".join(components)
        return hashlib.sha256(fingerprint_data.encode()).hexdigest()
    
    def _get_user_id(self, request: Request) -> Optional[str]:
        """Extract user ID from request if authenticated."""
        # Check for user in request state (set by auth middleware)
        if hasattr(request.state, "user") and request.state.user:
            return request.state.user.get("sub")
        
        # Check for API key in headers
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            # Could decode JWT here if needed
            pass
        
        return None


class IdempotencyKeyStore:
    """
    Store for idempotency keys with response caching.
    
    Allows clients to safely retry requests without side effects.
    """
    
    def __init__(self, cache=None):
        self._cache = cache
        self._default_ttl = 86400  # 24 hours
    
    async def get_response(self, key: str) -> Optional[Dict[str, Any]]:
        """Get cached response for idempotency key."""
        cache = self._cache or get_cache()
        return await cache.get(f"idempotency:response:{key}")
    
    async def store_response(
        self,
        key: str,
        status_code: int,
        body: Any,
        headers: Optional[Dict[str, str]] = None,
        ttl: Optional[int] = None,
    ) -> None:
        """Store response for idempotency key."""
        cache = self._cache or get_cache()
        await cache.set(
            f"idempotency:response:{key}",
            {
                "status_code": status_code,
                "body": body,
                "headers": headers or {},
                "stored_at": time.time(),
            },
            ttl=ttl or self._default_ttl,
        )
    
    async def is_processing(self, key: str) -> bool:
        """Check if request with this key is currently being processed."""
        cache = self._cache or get_cache()
        processing = await cache.get(f"idempotency:processing:{key}")
        return processing is not None
    
    async def mark_processing(self, key: str, ttl: int = 300) -> None:
        """Mark a key as being processed."""
        cache = self._cache or get_cache()
        await cache.set(
            f"idempotency:processing:{key}",
            {"started_at": time.time()},
            ttl=ttl,
        )
    
    async def unmark_processing(self, key: str) -> None:
        """Remove processing mark."""
        cache = self._cache or get_cache()
        await cache.delete(f"idempotency:processing:{key}")


# Global idempotency store
_idempotency_store: Optional[IdempotencyKeyStore] = None


def get_idempotency_store() -> IdempotencyKeyStore:
    """Get global idempotency store instance."""
    global _idempotency_store
    if _idempotency_store is None:
        _idempotency_store = IdempotencyKeyStore()
    return _idempotency_store
