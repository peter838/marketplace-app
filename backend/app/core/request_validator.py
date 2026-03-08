"""
Enhanced Request Validation with Timestamp and Nonce Checking
Prevents replay attacks and ensures request freshness.
"""
import time
import hmac
import hashlib
from typing import Optional, Dict, Any
from datetime import datetime, timedelta
from fastapi import Request, HTTPException, status
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestValidator:
    """
    Validates incoming requests for:
    - Timestamp freshness (prevents replay attacks)
    - Request signature (HMAC-SHA256)
    - Nonce uniqueness (prevents duplicate requests)
    """
    
    def __init__(
        self,
        max_age_seconds: int = 300,  # 5 minutes
        nonce_ttl_seconds: int = 3600,  # 1 hour
    ):
        self.max_age_seconds = max_age_seconds
        self.nonce_ttl_seconds = nonce_ttl_seconds
        self._seen_nonces: Dict[str, float] = {}  # In production, use Redis
    
    async def validate_request(
        self,
        request: Request,
        api_key: str,
        signature: Optional[str] = None,
        timestamp: Optional[str] = None,
        nonce: Optional[str] = None,
    ) -> bool:
        """
        Validate an incoming request.
        
        Args:
            request: FastAPI request object
            api_key: The API key used for the request
            signature: HMAC-SHA256 signature of the request
            timestamp: Unix timestamp of the request
            nonce: Unique nonce to prevent replay
            
        Returns:
            True if valid, raises HTTPException otherwise
        """
        # Validate timestamp
        if timestamp:
            if not self._validate_timestamp(timestamp):
                logger.warning(
                    "Request timestamp validation failed",
                    timestamp=timestamp,
                    client=request.client.host if request.client else "unknown",
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Request timestamp expired or invalid",
                )
        
        # Validate nonce
        if nonce:
            if not self._validate_nonce(nonce):
                logger.warning(
                    "Request nonce validation failed - possible replay attack",
                    nonce=nonce,
                    client=request.client.host if request.client else "unknown",
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Request nonce already used",
                )
        
        # Validate signature
        if signature and timestamp:
            body = await request.body()
            if not self._validate_signature(
                method=request.method,
                path=request.url.path,
                timestamp=timestamp,
                nonce=nonce,
                body=body,
                api_key=api_key,
                signature=signature,
            ):
                logger.warning(
                    "Request signature validation failed",
                    client=request.client.host if request.client else "unknown",
                )
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Invalid request signature",
                )
        
        return True
    
    def _validate_timestamp(self, timestamp: str) -> bool:
        """Validate that timestamp is within acceptable window."""
        try:
            request_time = int(timestamp)
            current_time = int(time.time())
            
            # Check if timestamp is in the future (clock skew)
            if request_time > current_time + 60:  # Allow 1 minute future skew
                return False
            
            # Check if timestamp is too old
            if current_time - request_time > self.max_age_seconds:
                return False
            
            return True
        except (ValueError, TypeError):
            return False
    
    def _validate_nonce(self, nonce: str) -> bool:
        """Validate that nonce hasn't been used before."""
        current_time = time.time()
        
        # Clean up old nonces
        self._cleanup_old_nonces(current_time)
        
        # Check if nonce was seen
        if nonce in self._seen_nonces:
            return False
        
        # Record nonce
        self._seen_nonces[nonce] = current_time
        return True
    
    def _cleanup_old_nonces(self, current_time: float) -> None:
        """Remove nonces older than TTL."""
        cutoff = current_time - self.nonce_ttl_seconds
        self._seen_nonces = {
            k: v for k, v in self._seen_nonces.items() if v > cutoff
        }
    
    def _validate_signature(
        self,
        method: str,
        path: str,
        timestamp: str,
        nonce: Optional[str],
        body: bytes,
        api_key: str,
        signature: str,
    ) -> bool:
        """Validate HMAC-SHA256 signature."""
        # Build signature payload
        payload_parts = [method.upper(), path, timestamp]
        if nonce:
            payload_parts.append(nonce)
        
        # Add body hash for POST/PUT/PATCH
        if method.upper() in ["POST", "PUT", "PATCH"] and body:
            body_hash = hashlib.sha256(body).hexdigest()
            payload_parts.append(body_hash)
        
        payload = "|".join(payload_parts)
        
        # Compute expected signature
        expected_signature = hmac.new(
            api_key.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        
        # Use constant-time comparison to prevent timing attacks
        return hmac.compare_digest(signature, expected_signature)
    
    def generate_signature(
        self,
        method: str,
        path: str,
        timestamp: str,
        nonce: Optional[str] = None,
        body: Optional[bytes] = None,
        api_key: Optional[str] = None,
    ) -> str:
        """
        Generate a request signature.
        
        Use this client-side to sign requests.
        """
        key = api_key or settings.ADMIN_API_KEY
        
        payload_parts = [method.upper(), path, timestamp]
        if nonce:
            payload_parts.append(nonce)
        
        if method.upper() in ["POST", "PUT", "PATCH"] and body:
            body_hash = hashlib.sha256(body).hexdigest()
            payload_parts.append(body_hash)
        
        payload = "|".join(payload_parts)
        
        return hmac.new(
            key.encode(),
            payload.encode(),
            hashlib.sha256,
        ).hexdigest()


# Global validator instance
request_validator = RequestValidator()
