"""
IP Allowlist middleware for admin endpoints.
Restricts access to sensitive endpoints based on IP address.
"""
import ipaddress
from typing import List, Optional, Union
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class IPAllowlistMiddleware(BaseHTTPMiddleware):
    """
    Middleware to restrict access based on IP allowlist.
    Supports individual IPs and CIDR notation.
    """
    
    def __init__(self, app, allowlist: Optional[List[str]] = None, 
                 paths: Optional[List[str]] = None):
        """
        Initialize IP allowlist middleware.
        
        Args:
            app: FastAPI application
            allowlist: List of allowed IPs or CIDR ranges
            paths: List of path prefixes to protect (e.g., ["/admin", "/api/v1/admin"])
        """
        super().__init__(app)
        self.allowlist = self._parse_allowlist(allowlist or [])
        self.paths = paths or ["/admin"]
        
        logger.info(
            f"IP allowlist middleware initialized",
            extra={
                "allowed_networks": len(self.allowlist),
                "protected_paths": self.paths,
            }
        )
    
    def _parse_allowlist(self, allowlist: List[str]) -> List[Union[ipaddress.IPv4Network, ipaddress.IPv6Network, ipaddress.IPv4Address, ipaddress.IPv6Address]]:
        """Parse allowlist entries into IP addresses or networks."""
        parsed = []
        for entry in allowlist:
            try:
                # Try as network first (CIDR notation)
                if "/" in entry:
                    parsed.append(ipaddress.ip_network(entry, strict=False))
                else:
                    parsed.append(ipaddress.ip_address(entry))
            except ValueError as e:
                logger.warning(f"Invalid IP allowlist entry: {entry} - {e}")
        return parsed
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request, handling proxies."""
        # Check X-Forwarded-For header (common with proxies)
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            # Take the first IP in the chain (closest to client)
            return forwarded_for.split(",")[0].strip()
        
        # Check X-Real-IP header
        real_ip = request.headers.get("X-Real-IP")
        if real_ip:
            return real_ip
        
        # Fall back to direct connection
        if request.client:
            return request.client.host
        
        return "unknown"
    
    def _is_ip_allowed(self, ip_str: str) -> bool:
        """Check if IP is in allowlist."""
        if not self.allowlist:
            # If no allowlist configured, allow all (in non-production)
            if not settings.is_production:
                return True
            # In production, deny if no allowlist
            return False
        
        try:
            client_ip = ipaddress.ip_address(ip_str)
            
            for allowed in self.allowlist:
                if isinstance(allowed, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
                    if client_ip in allowed:
                        return True
                elif client_ip == allowed:
                    return True
            
            return False
        except ValueError:
            logger.warning(f"Could not parse IP address: {ip_str}")
            return False
    
    def _should_check_path(self, path: str) -> bool:
        """Check if path should be protected."""
        for protected_path in self.paths:
            if path.startswith(protected_path):
                return True
        return False
    
    async def dispatch(self, request: Request, call_next):
        """Process request with IP allowlist check."""
        path = request.url.path
        
        # Skip if path is not protected
        if not self._should_check_path(path):
            return await call_next(request)
        
        client_ip = self._get_client_ip(request)
        
        # Check if IP is allowed
        if not self._is_ip_allowed(client_ip):
            logger.warning(
                f"Access denied from IP: {client_ip} to {path}",
                extra={
                    "client_ip": client_ip,
                    "path": path,
                    "user_agent": request.headers.get("User-Agent"),
                }
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: IP not in allowlist"
            )
        
        # Add client IP to request state for logging
        request.state.client_ip = client_ip
        
        return await call_next(request)


class IPAllowlist:
    """Standalone IP allowlist checker for use in dependencies."""
    
    def __init__(self, allowlist: Optional[List[str]] = None):
        self.allowlist = self._parse_allowlist(allowlist or [])
    
    def _parse_allowlist(self, allowlist: List[str]) -> List[Union[ipaddress.IPv4Network, ipaddress.IPv6Network, ipaddress.IPv4Address, ipaddress.IPv6Address]]:
        """Parse allowlist entries."""
        parsed = []
        for entry in allowlist:
            try:
                if "/" in entry:
                    parsed.append(ipaddress.ip_network(entry, strict=False))
                else:
                    parsed.append(ipaddress.ip_address(entry))
            except ValueError as e:
                logger.warning(f"Invalid IP allowlist entry: {entry} - {e}")
        return parsed
    
    def is_allowed(self, ip_str: str) -> bool:
        """Check if IP is allowed."""
        if not self.allowlist:
            return True
        
        try:
            client_ip = ipaddress.ip_address(ip_str)
            
            for allowed in self.allowlist:
                if isinstance(allowed, (ipaddress.IPv4Network, ipaddress.IPv6Network)):
                    if client_ip in allowed:
                        return True
                elif client_ip == allowed:
                    return True
            
            return False
        except ValueError:
            return False


def require_ip_allowlist(allowlist: Optional[List[str]] = None):
    """Dependency to require IP allowlist for specific endpoints."""
    checker = IPAllowlist(allowlist)
    
    async def dependency(request: Request):
        # Get client IP
        forwarded_for = request.headers.get("X-Forwarded-For")
        if forwarded_for:
            client_ip = forwarded_for.split(",")[0].strip()
        else:
            client_ip = request.client.host if request.client else "unknown"
        
        if not checker.is_allowed(client_ip):
            logger.warning(
                f"Endpoint access denied from IP: {client_ip}",
                extra={"client_ip": client_ip, "path": request.url.path}
            )
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied: IP not in allowlist"
            )
        
        return client_ip
    
    return dependency
