"""
CSRF Protection Module

Implements double-submit cookie pattern for CSRF protection.
This is more secure than session-based tokens for stateless APIs.
"""
import hashlib
import hmac
import secrets
import time
from typing import Optional

from fastapi import HTTPException, Request, Response
from fastapi.security import HTTPBearer

from app.core.config import settings


class CSRFProtection:
    """
    CSRF protection using double-submit cookie pattern.
    
    How it works:
    1. Server sets a CSRF token in a cookie (httpOnly=False so JS can read it)
    2. Client must send the same token in a header (X-CSRF-Token)
    3. Server validates that cookie token matches header token
    4. Tokens are signed with HMAC to prevent tampering
    """
    
    TOKEN_COOKIE_NAME = "csrf_token"
    TOKEN_HEADER_NAME = "X-CSRF-Token"
    TOKEN_EXPIRY_SECONDS = 3600  # 1 hour
    
    def __init__(self):
        self._secret = settings.SECRET_KEY.encode()
    
    def _generate_token(self, session_id: str) -> str:
        """Generate a signed CSRF token."""
        timestamp = str(int(time.time()))
        data = f"{session_id}:{timestamp}"
        signature = hmac.new(
            self._secret,
            data.encode(),
            hashlib.sha256
        ).hexdigest()[:16]
        return f"{session_id}:{timestamp}:{signature}"
    
    def _validate_token(self, token: str) -> bool:
        """Validate a CSRF token's signature and expiry."""
        try:
            parts = token.split(":")
            if len(parts) != 3:
                return False
            
            session_id, timestamp_str, signature = parts
            timestamp = int(timestamp_str)
            
            # Check expiry
            if time.time() - timestamp > self.TOKEN_EXPIRY_SECONDS:
                return False
            
            # Verify signature
            data = f"{session_id}:{timestamp_str}"
            expected_signature = hmac.new(
                self._secret,
                data.encode(),
                hashlib.sha256
            ).hexdigest()[:16]
            
            return hmac.compare_digest(signature, expected_signature)
        except (ValueError, IndexError):
            return False
    
    def generate_csrf_cookie(self, response: Response, session_id: Optional[str] = None) -> str:
        """
        Generate and set CSRF token cookie.
        
        Args:
            response: FastAPI response object
            session_id: Optional session identifier
            
        Returns:
            The generated CSRF token
        """
        if session_id is None:
            session_id = secrets.token_urlsafe(16)
        
        token = self._generate_token(session_id)
        
        # Set cookie with security flags
        response.set_cookie(
            key=self.TOKEN_COOKIE_NAME,
            value=token,
            httponly=False,  # Must be accessible by JavaScript
            secure=settings.is_production,
            samesite="strict",
            max_age=self.TOKEN_EXPIRY_SECONDS,
            path="/"
        )
        
        return token
    
    def validate_request(self, request: Request) -> bool:
        """
        Validate CSRF token from request.
        
        Args:
            request: FastAPI request object
            
        Returns:
            True if valid, raises HTTPException otherwise
        """
        # Skip validation for safe methods
        if request.method in ("GET", "HEAD", "OPTIONS", "TRACE"):
            return True
        
        # Get token from cookie
        cookie_token = request.cookies.get(self.TOKEN_COOKIE_NAME)
        if not cookie_token:
            raise HTTPException(
                status_code=403,
                detail="CSRF token missing from cookies"
            )
        
        # Get token from header
        header_token = request.headers.get(self.TOKEN_HEADER_NAME)
        if not header_token:
            raise HTTPException(
                status_code=403,
                detail=f"CSRF token missing from header {self.TOKEN_HEADER_NAME}"
            )
        
        # Validate both tokens
        if not self._validate_token(cookie_token):
            raise HTTPException(
                status_code=403,
                detail="Invalid or expired CSRF cookie token"
            )
        
        if not self._validate_token(header_token):
            raise HTTPException(
                status_code=403,
                detail="Invalid or expired CSRF header token"
            )
        
        # Compare session IDs from both tokens
        cookie_session = cookie_token.split(":")[0]
        header_session = header_token.split(":")[0]
        
        if not hmac.compare_digest(cookie_session, header_session):
            raise HTTPException(
                status_code=403,
                detail="CSRF token mismatch"
            )
        
        return True
    
    def refresh_token(self, request: Request, response: Response) -> str:
        """Refresh CSRF token for the current session."""
        cookie_token = request.cookies.get(self.TOKEN_COOKIE_NAME)
        if cookie_token and self._validate_token(cookie_token):
            session_id = cookie_token.split(":")[0]
        else:
            session_id = secrets.token_urlsafe(16)
        
        return self.generate_csrf_cookie(response, session_id)


# Global CSRF protection instance
csrf_protection = CSRFProtection()


class CSRFBearer(HTTPBearer):
    """
    FastAPI dependency for CSRF protection.
    
    Usage:
        @router.post("/api/action", dependencies=[Depends(csrf_bearer)])
        async def protected_action():
            pass
    """
    
    async def __call__(self, request: Request) -> bool:
        """Validate CSRF token for the request."""
        return csrf_protection.validate_request(request)


# Dependency instance
csrf_bearer = CSRFBearer(auto_error=False)


def get_csrf_token(response: Response) -> str:
    """
    FastAPI dependency to generate CSRF token.
    
    Usage:
        @router.get("/api/csrf-token")
        async def get_token(token: str = Depends(get_csrf_token)):
            return {"csrf_token": token}
    """
    return csrf_protection.generate_csrf_cookie(response)
