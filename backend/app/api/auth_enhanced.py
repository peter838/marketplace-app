"""
Enhanced Authentication API with JWT Refresh Token Rotation

Provides secure token-based authentication with refresh token rotation.
"""
from typing import Dict, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from pydantic import BaseModel, Field

from app.core.config import settings
from app.core.jwt_refresh import (
    jwt_refresh_manager,
    create_token_pair,
    refresh_access_token,
    decode_access_token,
    TokenPair,
)
from app.core.logging import get_logger
from app.core.rate_limiter import RateLimiter

logger = get_logger(__name__)
router = APIRouter(prefix="/auth", tags=["auth"])
security = HTTPBearer(auto_error=False)

# Rate limiters
login_rate_limiter = RateLimiter(requests=5, window=60)  # 5 login attempts per minute
refresh_rate_limiter = RateLimiter(requests=10, window=60)  # 10 refresh attempts per minute


# ============================================================================
# Schemas
# ============================================================================

class LoginRequest(BaseModel):
    """Login request schema."""
    email: str = Field(..., min_length=5, max_length=255)
    password: str = Field(..., min_length=8)
    device_info: Optional[Dict] = Field(default=None)


class LoginResponse(BaseModel):
    """Login response with tokens."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: Dict


class RefreshRequest(BaseModel):
    """Token refresh request."""
    refresh_token: str
    device_info: Optional[Dict] = Field(default=None)


class RefreshResponse(BaseModel):
    """Token refresh response."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int


class LogoutRequest(BaseModel):
    """Logout request."""
    refresh_token: Optional[str] = None
    logout_all: bool = False


class TokenInfoResponse(BaseModel):
    """Token information response."""
    valid: bool
    user_id: Optional[str] = None
    roles: Optional[list] = None
    expires_at: Optional[int] = None
    token_family: Optional[str] = None


# ============================================================================
# Helper Functions
# ============================================================================

def get_device_info(request: Request) -> Dict:
    """Extract device info from request."""
    return {
        "user_agent": request.headers.get("user-agent", ""),
        "accept_language": request.headers.get("accept-language", ""),
        "platform": "web",  # Could be enhanced with client hints
    }


def get_client_ip(request: Request) -> str:
    """Get client IP address."""
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


async def verify_admin_credentials(email: str, password: str) -> Optional[Dict]:
    """Verify admin credentials against stored hash."""
    # In production, this would check against database
    # For now, use environment-based admin credentials
    admin_email = getattr(settings, "ADMIN_EMAIL", "admin@sourcesage.co")
    admin_password_hash = getattr(settings, "ADMIN_PASSWORD_HASH", "")
    
    # Simple check for development (use proper hashing in production)
    if email == admin_email and password == getattr(settings, "ADMIN_PASSWORD", ""):
        return {
            "id": "admin-1",
            "email": admin_email,
            "role": "admin",
            "name": "Administrator",
        }
    
    return None


# ============================================================================
# Endpoints
# ============================================================================

@router.post("/login", response_model=LoginResponse)
async def login(
    request: Request,
    response: Response,
    login_data: LoginRequest
) -> LoginResponse:
    """
    Authenticate user and return token pair.
    
    Rate limited to 5 attempts per minute per IP.
    """
    client_ip = get_client_ip(request)
    
    # Check rate limit
    if not await login_rate_limiter.is_allowed(f"login:{client_ip}"):
        logger.warning("Login rate limit exceeded", ip=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many login attempts. Please try again later."
        )
    
    # Verify credentials
    user = await verify_admin_credentials(login_data.email, login_data.password)
    
    if not user:
        logger.warning(
            "Failed login attempt",
            email=login_data.email,
            ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Get device info
    device_info = login_data.device_info or get_device_info(request)
    
    # Create token pair
    token_pair = await create_token_pair(
        user_id=user["id"],
        roles=[user["role"]],
        device_info=device_info,
        ip_address=client_ip,
        extra_claims={
            "email": user["email"],
            "name": user["name"],
        }
    )
    
    logger.info(
        "User logged in",
        user_id=user["id"],
        email=user["email"],
        ip=client_ip,
    )
    
    return LoginResponse(
        access_token=token_pair.access_token,
        refresh_token=token_pair.refresh_token,
        token_type=token_pair.token_type,
        expires_in=token_pair.expires_in,
        user=user,
    )


@router.post("/refresh", response_model=RefreshResponse)
async def refresh_token(
    request: Request,
    refresh_data: RefreshRequest
) -> RefreshResponse:
    """
    Refresh access token using refresh token.
    
    Implements token rotation - returns new refresh token and invalidates old one.
    Rate limited to 10 attempts per minute per IP.
    """
    client_ip = get_client_ip(request)
    
    # Check rate limit
    if not await refresh_rate_limiter.is_allowed(f"refresh:{client_ip}"):
        logger.warning("Token refresh rate limit exceeded", ip=client_ip)
        raise HTTPException(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            detail="Too many refresh attempts. Please try again later."
        )
    
    # Get device info
    device_info = refresh_data.device_info or get_device_info(request)
    
    # Refresh tokens
    token_pair = await refresh_access_token(
        refresh_token=refresh_data.refresh_token,
        device_info=device_info,
        ip_address=client_ip,
    )
    
    if not token_pair:
        logger.warning(
            "Invalid refresh token attempt",
            ip=client_ip,
        )
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token"
        )
    
    logger.info("Token refreshed", ip=client_ip)
    
    return RefreshResponse(
        access_token=token_pair.access_token,
        refresh_token=token_pair.refresh_token,
        token_type=token_pair.token_type,
        expires_in=token_pair.expires_in,
    )


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    logout_data: LogoutRequest,
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> None:
    """
    Logout user and revoke tokens.
    
    If refresh_token is provided, revokes that specific token.
    If logout_all is True, revokes all tokens for the user.
    """
    client_ip = get_client_ip(request)
    
    # Revoke specific refresh token if provided
    if logout_data.refresh_token:
        await jwt_refresh_manager.revoke_refresh_token(logout_data.refresh_token)
    
    # Revoke all tokens if requested
    if logout_data.logout_all and credentials:
        token = credentials.credentials
        payload = decode_access_token(token, verify_exp=False)
        if payload and "sub" in payload:
            await jwt_refresh_manager.revoke_all_user_tokens(payload["sub"])
    
    logger.info("User logged out", ip=client_ip)


@router.get("/token-info", response_model=TokenInfoResponse)
async def token_info(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> TokenInfoResponse:
    """Get information about the current access token."""
    if not credentials:
        return TokenInfoResponse(valid=False)
    
    payload = decode_access_token(credentials.credentials)
    
    if not payload:
        return TokenInfoResponse(valid=False)
    
    return TokenInfoResponse(
        valid=True,
        user_id=payload.get("sub"),
        roles=payload.get("roles", []),
        expires_at=payload.get("exp"),
        token_family=payload.get("token_family"),
    )


@router.post("/revoke-all", status_code=status.HTTP_204_NO_CONTENT)
async def revoke_all_tokens(
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> None:
    """Revoke all refresh tokens for the current user."""
    if not credentials:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required"
        )
    
    payload = decode_access_token(credentials.credentials)
    if not payload or "sub" not in payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token"
        )
    
    count = await jwt_refresh_manager.revoke_all_user_tokens(payload["sub"])
    
    logger.info(
        "All tokens revoked for user",
        user_id=payload["sub"],
        count=count,
    )
