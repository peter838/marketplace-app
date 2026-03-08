"""
Security Hardening Features

Additional security features for enterprise deployments:
- Content Security Policy (CSP) reporting
- HSTS preload support
- security.txt endpoint
- Enhanced password policy
- Session timeout warnings
"""
import re
import hashlib
import secrets
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from fastapi import APIRouter, Request, HTTPException
from fastapi.responses import PlainTextResponse, JSONResponse
from pydantic import BaseModel, Field

from app.core.logging import get_logger

logger = get_logger(__name__)
router = APIRouter(prefix="/.well-known", tags=["security"])


# ============== Content Security Policy Reporting ==============

class CSPReport(BaseModel):
    """CSP violation report."""
    document_uri: str = Field(..., description="URI of the document where violation occurred")
    referrer: Optional[str] = Field(None, description="Referrer of the document")
    blocked_uri: Optional[str] = Field(None, description="URI of the blocked resource")
    violated_directive: str = Field(..., description="Violated CSP directive")
    original_policy: Optional[str] = Field(None, description="Original policy")
    disposition: Optional[str] = Field(None, description="Disposition (enforce or report)")
    effective_directive: Optional[str] = Field(None, description="Effective directive")
    script_sample: Optional[str] = Field(None, description="Sample of violating script")
    status_code: Optional[int] = Field(None, description="HTTP status code")
    line_number: Optional[int] = Field(None, description="Line number of violation")
    column_number: Optional[int] = Field(None, description="Column number of violation")
    source_file: Optional[str] = Field(None, description="Source file of violation")


class CSPReportRequest(BaseModel):
    """CSP report request body."""
    csp_report: CSPReport


@router.post("/csp-report", summary="Report CSP violations")
async def report_csp_violation(report: CSPReportRequest, request: Request):
    """
    Endpoint to receive Content Security Policy violation reports.
    
    Clients with CSP report-uri directive will send violation reports here.
    """
    csp_report = report.csp_report
    
    # Log the violation
    logger.warning(
        "CSP violation reported",
        document_uri=csp_report.document_uri,
        violated_directive=csp_report.violated_directive,
        blocked_uri=csp_report.blocked_uri,
        source_ip=request.client.host if request.client else None,
    )
    
    # Store for analysis (in production, send to SIEM or analytics)
    # For now, just acknowledge receipt
    return {"status": "reported"}


@router.get("/csp-report/stats", summary="Get CSP violation statistics")
async def get_csp_stats():
    """Get aggregated CSP violation statistics."""
    # In production, this would query a database
    return {
        "total_reports_24h": 0,
        "top_violated_directives": [],
        "top_blocked_uris": [],
    }


# ============== Security.txt ==============

SECURITY_TXT_TEMPLATE = """# Security Policy
Contact: mailto:security@example.com
Contact: https://example.com/security/contact
Expires: {expires}
Preferred-Languages: en
Canonical: https://example.com/.well-known/security.txt
Policy: https://example.com/security/policy
Hiring: https://example.com/careers
Acknowledgments: https://example.com/security/hall-of-fame

# Our security policy
# 1. We appreciate responsible disclosure
# 2. We aim to respond within 48 hours
# 3. We do not take legal action against good faith researchers
"""


@router.get("/security.txt", response_class=PlainTextResponse, summary="Get security.txt")
async def get_security_txt():
    """
    security.txt endpoint for security researchers.
    
    Follows RFC 9116: https://www.rfc-editor.org/rfc/rfc9116
    """
    expires = (datetime.utcnow() + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    return SECURITY_TXT_TEMPLATE.format(expires=expires)


# ============== HSTS Preload ==============

class HSTSSettings:
    """HSTS (HTTP Strict Transport Security) settings."""
    
    def __init__(
        self,
        max_age: int = 31536000,  # 1 year
        include_subdomains: bool = True,
        preload: bool = True,
    ):
        self.max_age = max_age
        self.include_subdomains = include_subdomains
        self.preload = preload
    
    def get_header_value(self) -> str:
        """Generate HSTS header value."""
        value = f"max-age={self.max_age}"
        if self.include_subdomains:
            value += "; includeSubDomains"
        if self.preload:
            value += "; preload"
        return value


def get_hsts_middleware(settings: Optional[HSTSSettings] = None):
    """
    Create HSTS middleware.
    
    Adds Strict-Transport-Security header to all responses.
    """
    from starlette.middleware.base import BaseHTTPMiddleware
    
    hsts_settings = settings or HSTSSettings()
    header_value = hsts_settings.get_header_value()
    
    class HSTSMiddleware(BaseHTTPMiddleware):
        async def dispatch(self, request: Request, call_next):
            response = await call_next(request)
            
            # Only add HSTS header for HTTPS requests
            if request.url.scheme == "https":
                response.headers["Strict-Transport-Security"] = header_value
            
            return response
    
    return HSTSMiddleware


# ============== Enhanced Password Policy ==============

class PasswordPolicy:
    """
    Enhanced password policy validation.
    
    Enforces strong password requirements:
    - Minimum length (default: 12)
    - Complexity requirements (upper, lower, digit, special)
    - No common passwords
    - No password in username/email
    """
    
    MIN_LENGTH = 12
    MAX_LENGTH = 128
    COMMON_PASSWORDS = {
        "password", "123456", "12345678", "qwerty", "abc123",
        "password123", "admin", "letmein", "welcome", "monkey",
    }
    
    def __init__(
        self,
        min_length: int = MIN_LENGTH,
        max_length: int = MAX_LENGTH,
        require_uppercase: bool = True,
        require_lowercase: bool = True,
        require_digit: bool = True,
        require_special: bool = True,
    ):
        self.min_length = min_length
        self.max_length = max_length
        self.require_uppercase = require_uppercase
        self.require_lowercase = require_lowercase
        self.require_digit = require_digit
        self.require_special = require_special
    
    def validate(self, password: str, username: str = "", email: str = "") -> Dict[str, Any]:
        """
        Validate password against policy.
        
        Returns:
            Dict with 'valid' (bool) and 'errors' (list of str)
        """
        errors = []
        
        # Length check
        if len(password) < self.min_length:
            errors.append(f"Password must be at least {self.min_length} characters")
        if len(password) > self.max_length:
            errors.append(f"Password must not exceed {self.max_length} characters")
        
        # Complexity checks
        if self.require_uppercase and not re.search(r'[A-Z]', password):
            errors.append("Password must contain at least one uppercase letter")
        if self.require_lowercase and not re.search(r'[a-z]', password):
            errors.append("Password must contain at least one lowercase letter")
        if self.require_digit and not re.search(r'\d', password):
            errors.append("Password must contain at least one digit")
        if self.require_special and not re.search(r'[!@#$%^&*(),.?":{}|<>\[\]\\;\'\/+=_~-]', password):
            errors.append("Password must contain at least one special character")
        
        # Common password check
        if password.lower() in self.COMMON_PASSWORDS:
            errors.append("Password is too common")
        
        # Username/email similarity check
        password_lower = password.lower()
        if username and username.lower() in password_lower:
            errors.append("Password cannot contain your username")
        if email:
            email_local = email.split("@")[0].lower()
            if email_local in password_lower:
                errors.append("Password cannot contain your email")
        
        return {
            "valid": len(errors) == 0,
            "errors": errors,
            "strength": self._calculate_strength(password),
        }
    
    def _calculate_strength(self, password: str) -> str:
        """Calculate password strength score."""
        score = 0
        
        # Length score
        if len(password) >= 16:
            score += 3
        elif len(password) >= 12:
            score += 2
        elif len(password) >= 8:
            score += 1
        
        # Complexity score
        if re.search(r'[A-Z]', password):
            score += 1
        if re.search(r'[a-z]', password):
            score += 1
        if re.search(r'\d', password):
            score += 1
        if re.search(r'[!@#$%^&*(),.?":{}|<>\[\]\\;\'\/+=_~-]', password):
            score += 1
        
        # Map score to strength
        if score >= 6:
            return "very_strong"
        elif score >= 4:
            return "strong"
        elif score >= 2:
            return "medium"
        return "weak"


# Global password policy instance
password_policy = PasswordPolicy()


# ============== Session Timeout Warnings ==============

class SessionTimeoutManager:
    """
    Manages session timeouts with warning notifications.
    
    Provides endpoints for:
    - Getting session status (time remaining)
    - Extending session (keep-alive)
    - Session timeout warnings
    """
    
    DEFAULT_TIMEOUT = 1800  # 30 minutes
    WARNING_THRESHOLD = 300  # 5 minutes before timeout
    
    def __init__(
        self,
        timeout: int = DEFAULT_TIMEOUT,
        warning_threshold: int = WARNING_THRESHOLD,
    ):
        self.timeout = timeout
        self.warning_threshold = warning_threshold
    
    def get_session_status(self, session_start: datetime) -> Dict[str, Any]:
        """Get current session status."""
        elapsed = (datetime.utcnow() - session_start).total_seconds()
        remaining = max(0, self.timeout - elapsed)
        
        return {
            "active": remaining > 0,
            "total_timeout": self.timeout,
            "elapsed": int(elapsed),
            "remaining": int(remaining),
            "warning": remaining <= self.warning_threshold,
            "warning_threshold": self.warning_threshold,
        }


# API endpoints for session management
@router.get("/session/status", summary="Get session status")
async def get_session_status(request: Request):
    """Get current session status including time remaining."""
    # In production, get session start from session/JWT
    # For now, return example
    return {
        "active": True,
        "remaining": 1500,
        "warning": False,
    }


@router.post("/session/extend", summary="Extend session")
async def extend_session(request: Request):
    """Extend session timeout (keep-alive)."""
    # In production, update session/JWT expiration
    return {
        "extended": True,
        "new_timeout": 1800,
    }
