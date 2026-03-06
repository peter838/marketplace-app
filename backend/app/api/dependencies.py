"""Common API dependencies for injection."""
from typing import Annotated
from fastapi import Depends, HTTPException, status, Request
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

from app.services.marketplace_service import MarketplaceService
from app.services.admin_service import AdminService
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)
security = HTTPBearer(auto_error=False)


def get_marketplace_service() -> MarketplaceService:
    """Dependency to get marketplace service instance."""
    return MarketplaceService()


def get_admin_service() -> AdminService:
    """Dependency to get admin service instance."""
    return AdminService()


async def verify_admin_token(
    request: Request,
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)] = None,
) -> str:
    """
    Verify admin API token from Authorization header.
    
    Args:
        request: FastAPI request object
        credentials: Bearer token credentials
        
    Returns:
        Admin identifier if valid
        
    Raises:
        HTTPException: If authentication fails
    """
    # Check for API key in header
    api_key = request.headers.get("X-API-Key")
    
    # Also check Authorization Bearer token
    if credentials and credentials.scheme == "Bearer":
        api_key = credentials.credentials
    
    if not api_key:
        logger.warning("Admin access attempted without API key", 
                      path=request.url.path,
                      client_ip=request.client.host if request.client else None)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    # In production, validate against database or secure store
    # For now, compare against configured admin key
    if api_key != settings.ADMIN_API_KEY:
        logger.warning("Admin access attempted with invalid API key",
                      path=request.url.path,
                      client_ip=request.client.host if request.client else None)
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Invalid API key",
        )
    
    return "admin"


async def optional_auth(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(security)] = None,
) -> str | None:
    """
    Optional authentication - returns user ID if authenticated, None otherwise.
    
    Use this for endpoints that work for both authenticated and anonymous users.
    """
    if credentials and credentials.scheme == "Bearer":
        # TODO: Implement JWT validation
        return credentials.credentials
    return None
