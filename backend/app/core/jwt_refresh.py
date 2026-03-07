"""
JWT Refresh Token System with Rotation

Implements secure refresh token rotation for enhanced security.
"""
import secrets
import time
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Set, Tuple

from jose import JWTError, jwt

from app.core.cache import get_cache
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


# Token configuration
ACCESS_TOKEN_EXPIRE_MINUTES = 15  # Short-lived access tokens
REFRESH_TOKEN_EXPIRE_DAYS = 7  # Longer-lived refresh tokens
REFRESH_TOKEN_ROTATION_ENABLED = True  # Enable token rotation
MAX_REFRESH_TOKENS_PER_USER = 5  # Limit concurrent sessions
TOKEN_FAMILY_PREFIX = "token_family:"
REFRESH_TOKEN_PREFIX = "refresh_token:"
BLACKLIST_PREFIX = "token_blacklist:"


@dataclass
class TokenPair:
    """Access and refresh token pair."""
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int = ACCESS_TOKEN_EXPIRE_MINUTES * 60


@dataclass
class RefreshTokenData:
    """Stored refresh token metadata."""
    user_id: str
    token_family: str
    jti: str  # Unique token ID
    created_at: float
    expires_at: float
    rotated_from: Optional[str] = None  # Previous token in family (for rotation detection)
    device_info: Optional[Dict] = None
    ip_address: Optional[str] = None


class JWTRefreshManager:
    """Manages JWT refresh tokens with rotation and security features."""
    
    def __init__(self):
        self.secret_key = settings.SECRET_KEY
        self.algorithm = "HS256"
    
    def _generate_jti(self) -> str:
        """Generate unique token ID."""
        return secrets.token_urlsafe(32)
    
    def _generate_token_family(self) -> str:
        """Generate new token family ID."""
        return secrets.token_urlsafe(16)
    
    async def _store_refresh_token(self, token_data: RefreshTokenData) -> None:
        """Store refresh token metadata in cache."""
        key = f"{REFRESH_TOKEN_PREFIX}{token_data.jti}"
        value = {
            "user_id": token_data.user_id,
            "token_family": token_data.token_family,
            "jti": token_data.jti,
            "created_at": token_data.created_at,
            "expires_at": token_data.expires_at,
            "rotated_from": token_data.rotated_from,
            "device_info": token_data.device_info,
            "ip_address": token_data.ip_address,
        }
        
        cache = get_cache()
        ttl = int(token_data.expires_at - time.time())
        if ttl > 0:
            await cache.set(key, value, ttl=ttl)
        
        # Add to token family
        family_key = f"{TOKEN_FAMILY_PREFIX}{token_data.token_family}"
        family_tokens = await cache.get(family_key) or []
        family_tokens.append(token_data.jti)
        await cache.set(family_key, family_tokens, ttl=REFRESH_TOKEN_EXPIRE_DAYS * 86400)
    
    async def _get_refresh_token(self, jti: str) -> Optional[RefreshTokenData]:
        """Get refresh token metadata from cache."""
        key = f"{REFRESH_TOKEN_PREFIX}{jti}"
        cache = get_cache()
        value = await cache.get(key)
        
        if not value:
            return None
        
        return RefreshTokenData(
            user_id=value["user_id"],
            token_family=value["token_family"],
            jti=value["jti"],
            created_at=value["created_at"],
            expires_at=value["expires_at"],
            rotated_from=value.get("rotated_from"),
            device_info=value.get("device_info"),
            ip_address=value.get("ip_address"),
        )
    
    async def _blacklist_token(self, jti: str, expires_at: float) -> None:
        """Add token to blacklist."""
        key = f"{BLACKLIST_PREFIX}{jti}"
        cache = get_cache()
        ttl = int(expires_at - time.time())
        if ttl > 0:
            await cache.set(key, {"blacklisted_at": time.time()}, ttl=ttl)
        
        logger.info("Token blacklisted", jti=jti)
    
    async def _is_token_blacklisted(self, jti: str) -> bool:
        """Check if token is blacklisted."""
        key = f"{BLACKLIST_PREFIX}{jti}"
        cache = get_cache()
        return await cache.get(key) is not None
    
    async def _revoke_token_family(self, token_family: str) -> None:
        """Revoke all tokens in a family (for security breaches)."""
        family_key = f"{TOKEN_FAMILY_PREFIX}{token_family}"
        cache = get_cache()
        family_tokens = await cache.get(family_key) or []
        
        for jti in family_tokens:
            token_data = await self._get_refresh_token(jti)
            if token_data:
                await self._blacklist_token(jti, token_data.expires_at)
        
        await cache.delete(family_key)
        
        logger.warning(
            "Token family revoked",
            token_family=token_family,
            tokens_revoked=len(family_tokens)
        )
    
    async def _enforce_max_tokens_per_user(self, user_id: str, max_tokens: int = MAX_REFRESH_TOKENS_PER_USER) -> None:
        """Enforce maximum number of refresh tokens per user."""
        # This is a simplified implementation
        # In production, you'd maintain a user -> tokens index
        pass
    
    def create_access_token(
        self,
        user_id: str,
        roles: List[str],
        token_family: str,
        extra_claims: Optional[Dict] = None
    ) -> str:
        """Create a new access token."""
        now = datetime.utcnow()
        expires = now + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
        jti = self._generate_jti()
        
        claims = {
            "sub": user_id,
            "roles": roles,
            "token_family": token_family,
            "jti": jti,
            "type": "access",
            "iat": now,
            "exp": expires,
        }
        
        if extra_claims:
            claims.update(extra_claims)
        
        return jwt.encode(claims, self.secret_key, algorithm=self.algorithm)
    
    async def create_refresh_token(
        self,
        user_id: str,
        token_family: Optional[str] = None,
        rotated_from: Optional[str] = None,
        device_info: Optional[Dict] = None,
        ip_address: Optional[str] = None
    ) -> Tuple[str, RefreshTokenData]:
        """Create a new refresh token."""
        if token_family is None:
            token_family = self._generate_token_family()
        
        jti = self._generate_jti()
        now = time.time()
        expires = now + (REFRESH_TOKEN_EXPIRE_DAYS * 86400)
        
        token_data = RefreshTokenData(
            user_id=user_id,
            token_family=token_family,
            jti=jti,
            created_at=now,
            expires_at=expires,
            rotated_from=rotated_from,
            device_info=device_info,
            ip_address=ip_address,
        )
        
        # Store token metadata
        await self._store_refresh_token(token_data)
        
        # Create JWT
        claims = {
            "sub": user_id,
            "token_family": token_family,
            "jti": jti,
            "type": "refresh",
            "iat": datetime.utcnow(),
            "exp": datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS),
        }
        
        refresh_token = jwt.encode(claims, self.secret_key, algorithm=self.algorithm)
        
        return refresh_token, token_data
    
    async def create_token_pair(
        self,
        user_id: str,
        roles: List[str],
        device_info: Optional[Dict] = None,
        ip_address: Optional[str] = None,
        extra_claims: Optional[Dict] = None
    ) -> TokenPair:
        """Create a new access/refresh token pair."""
        token_family = self._generate_token_family()
        
        access_token = self.create_access_token(
            user_id=user_id,
            roles=roles,
            token_family=token_family,
            extra_claims=extra_claims
        )
        
        refresh_token, _ = await self.create_refresh_token(
            user_id=user_id,
            token_family=token_family,
            device_info=device_info,
            ip_address=ip_address
        )
        
        logger.info(
            "Token pair created",
            user_id=user_id,
            token_family=token_family,
            ip_address=ip_address
        )
        
        return TokenPair(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
        )
    
    async def refresh_access_token(
        self,
        refresh_token: str,
        device_info: Optional[Dict] = None,
        ip_address: Optional[str] = None
    ) -> Optional[TokenPair]:
        """
        Refresh access token using refresh token.
        
        Implements token rotation - returns new refresh token and invalidates old one.
        """
        try:
            # Decode and verify refresh token
            payload = jwt.decode(refresh_token, self.secret_key, algorithms=[self.algorithm])
            
            # Verify it's a refresh token
            if payload.get("type") != "refresh":
                logger.warning("Invalid token type for refresh", jti=payload.get("jti"))
                return None
            
            jti = payload.get("jti")
            user_id = payload.get("sub")
            token_family = payload.get("token_family")
            
            if not all([jti, user_id, token_family]):
                logger.warning("Missing claims in refresh token")
                return None
            
            # Check if token is blacklisted
            if await self._is_token_blacklisted(jti):
                logger.warning("Attempted use of blacklisted token", jti=jti, user_id=user_id)
                # Potential token theft - revoke entire family
                await self._revoke_token_family(token_family)
                return None
            
            # Get stored token data
            token_data = await self._get_refresh_token(jti)
            if not token_data:
                logger.warning("Refresh token not found in store", jti=jti)
                return None
            
            # Check if token has expired
            if time.time() > token_data.expires_at:
                logger.info("Refresh token expired", jti=jti)
                return None
            
            # Get user roles (would typically come from database)
            roles = payload.get("roles", [])
            
            if REFRESH_TOKEN_ROTATION_ENABLED:
                # Blacklist the used refresh token
                await self._blacklist_token(jti, token_data.expires_at)
                
                # Create new token pair with same family
                new_access_token = self.create_access_token(
                    user_id=user_id,
                    roles=roles,
                    token_family=token_family
                )
                
                new_refresh_token, _ = await self.create_refresh_token(
                    user_id=user_id,
                    token_family=token_family,
                    rotated_from=jti,
                    device_info=device_info,
                    ip_address=ip_address
                )
                
                logger.info(
                    "Token rotated",
                    user_id=user_id,
                    token_family=token_family,
                    old_jti=jti,
                    new_jti=new_refresh_token[:20] + "..."
                )
                
                return TokenPair(
                    access_token=new_access_token,
                    refresh_token=new_refresh_token,
                    expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
                )
            else:
                # Just create new access token
                access_token = self.create_access_token(
                    user_id=user_id,
                    roles=roles,
                    token_family=token_family
                )
                
                return TokenPair(
                    access_token=access_token,
                    refresh_token=refresh_token,  # Return same refresh token
                    expires_in=ACCESS_TOKEN_EXPIRE_MINUTES * 60
                )
        
        except JWTError as e:
            logger.warning("Invalid refresh token", error=str(e))
            return None
    
    async def revoke_refresh_token(self, refresh_token: str) -> bool:
        """Revoke a specific refresh token."""
        try:
            payload = jwt.decode(
                refresh_token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": False}
            )
            
            jti = payload.get("jti")
            if not jti:
                return False
            
            token_data = await self._get_refresh_token(jti)
            if token_data:
                await self._blacklist_token(jti, token_data.expires_at)
            
            return True
        except JWTError:
            return False
    
    async def revoke_all_user_tokens(self, user_id: str) -> int:
        """Revoke all refresh tokens for a user."""
        # This would require a user -> tokens index
        # For now, return 0
        logger.info("Revoking all tokens for user", user_id=user_id)
        return 0
    
    def decode_access_token(self, token: str, verify_exp: bool = True) -> Optional[Dict]:
        """Decode and validate access token."""
        try:
            payload = jwt.decode(
                token,
                self.secret_key,
                algorithms=[self.algorithm],
                options={"verify_exp": verify_exp}
            )
            
            if payload.get("type") != "access":
                return None
            
            return payload
        except JWTError:
            return None


# Global refresh manager
jwt_refresh_manager = JWTRefreshManager()


# Convenience functions
async def create_token_pair(
    user_id: str,
    roles: List[str],
    **kwargs
) -> TokenPair:
    """Create access/refresh token pair."""
    return await jwt_refresh_manager.create_token_pair(user_id, roles, **kwargs)


async def refresh_access_token(refresh_token: str, **kwargs) -> Optional[TokenPair]:
    """Refresh access token."""
    return await jwt_refresh_manager.refresh_access_token(refresh_token, **kwargs)


def decode_access_token(token: str, verify_exp: bool = True) -> Optional[Dict]:
    """Decode access token."""
    return jwt_refresh_manager.decode_access_token(token, verify_exp)
