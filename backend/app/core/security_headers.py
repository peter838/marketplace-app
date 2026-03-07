"""
Security headers middleware with Content Security Policy (CSP) support.

This module provides configurable security headers including CSP,
HSTS, and other modern security headers for the FastAPI application.
"""
from typing import Callable, Awaitable
from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.types import ASGIApp

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """
    Middleware to add comprehensive security headers to all responses.
    
    Includes:
    - Content Security Policy (CSP)
    - Strict Transport Security (HSTS)
    - X-Content-Type-Options
    - X-Frame-Options
    - X-XSS-Protection
    - Referrer-Policy
    - Permissions-Policy
    """
    
    def __init__(
        self,
        app: ASGIApp,
        csp_policy: dict[str, str] | None = None,
        enable_hsts: bool = True,
        hsts_max_age: int = 31536000,
        hsts_include_subdomains: bool = True,
        hsts_preload: bool = True,
    ):
        super().__init__(app)
        self.csp_policy = csp_policy or self._default_csp_policy()
        self.enable_hsts = enable_hsts
        self.hsts_max_age = hsts_max_age
        self.hsts_include_subdomains = hsts_include_subdomains
        self.hsts_preload = hsts_preload
    
    @staticmethod
    def _default_csp_policy() -> dict[str, str]:
        """Generate default CSP policy directives."""
        return {
            "default-src": "'self'",
            "script-src": "'self' 'unsafe-inline' 'unsafe-eval'",
            "style-src": "'self' 'unsafe-inline'",
            "img-src": "'self' data: https: blob:",
            "font-src": "'self' data:",
            "connect-src": "'self' https:",
            "media-src": "'self' https:",
            "object-src": "'none'",
            "frame-ancestors": "'none'",
            "base-uri": "'self'",
            "form-action": "'self'",
            "upgrade-insecure-requests": "",
        }
    
    def _build_csp_header(self) -> str:
        """Build CSP header string from policy dictionary."""
        directives = []
        for directive, value in self.csp_policy.items():
            if value:
                directives.append(f"{directive} {value}")
            else:
                directives.append(directive)
        return "; ".join(directives)
    
    def _build_hsts_header(self) -> str:
        """Build HSTS header string."""
        parts = [f"max-age={self.hsts_max_age}"]
        if self.hsts_include_subdomains:
            parts.append("includeSubDomains")
        if self.hsts_preload:
            parts.append("preload")
        return "; ".join(parts)
    
    async def dispatch(
        self, request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Add security headers to response."""
        response = await call_next(request)
        
        # Content Security Policy
        response.headers["Content-Security-Policy"] = self._build_csp_header()
        
        # Strict Transport Security (only in production)
        if self.enable_hsts and settings.is_production:
            response.headers["Strict-Transport-Security"] = self._build_hsts_header()
        
        # Prevent MIME type sniffing
        response.headers["X-Content-Type-Options"] = "nosniff"
        
        # Prevent clickjacking
        response.headers["X-Frame-Options"] = "DENY"
        
        # XSS Protection (legacy browsers)
        response.headers["X-XSS-Protection"] = "1; mode=block"
        
        # Referrer Policy
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        
        # Permissions Policy (formerly Feature Policy)
        response.headers["Permissions-Policy"] = (
            "accelerometer=(), "
            "camera=(), "
            "geolocation=(), "
            "gyroscope=(), "
            "magnetometer=(), "
            "microphone=(), "
            "payment=(), "
            "usb=()"
        )
        
        # Cross-Origin policies
        response.headers["Cross-Origin-Embedder-Policy"] = "require-corp"
        response.headers["Cross-Origin-Opener-Policy"] = "same-origin"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        
        return response


class CSPReportHandler:
    """Handler for CSP violation reports."""
    
    @staticmethod
    async def handle_report(request: Request) -> dict:
        """Process CSP violation report."""
        try:
            report = await request.json()
            csp_report = report.get("csp-report", {})
            
            logger.warning(
                "CSP violation reported",
                document_uri=csp_report.get("document-uri"),
                violated_directive=csp_report.get("violated-directive"),
                blocked_uri=csp_report.get("blocked-uri"),
                source_file=csp_report.get("source-file"),
                line_number=csp_report.get("line-number"),
            )
            
            return {"status": "report_received"}
        except Exception as e:
            logger.error("Failed to process CSP report", error=str(e))
            return {"status": "error", "message": "Invalid report format"}


def get_csp_middleware(
    additional_script_src: list[str] | None = None,
    additional_style_src: list[str] | None = None,
    additional_img_src: list[str] | None = None,
    additional_connect_src: list[str] | None = None,
) -> SecurityHeadersMiddleware:
    """
    Factory function to create security headers middleware with custom CSP.
    
    Args:
        additional_script_src: Additional allowed script sources
        additional_style_src: Additional allowed style sources
        additional_img_src: Additional allowed image sources
        additional_connect_src: Additional allowed connect sources
    
    Returns:
        Configured SecurityHeadersMiddleware instance
    """
    policy = SecurityHeadersMiddleware._default_csp_policy()
    
    if additional_script_src:
        policy["script-src"] += " " + " ".join(additional_script_src)
    
    if additional_style_src:
        policy["style-src"] += " " + " ".join(additional_style_src)
    
    if additional_img_src:
        policy["img-src"] += " " + " ".join(additional_img_src)
    
    if additional_connect_src:
        policy["connect-src"] += " " + " ".join(additional_connect_src)
    
    return SecurityHeadersMiddleware(
        app=None,  # Will be set by FastAPI
        csp_policy=policy,
    )
