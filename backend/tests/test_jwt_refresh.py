"""
Tests for JWT Refresh Token System
"""
import pytest
import time
from datetime import datetime, timedelta

from jose import jwt

from app.core.jwt_refresh import (
    JWTRefreshManager,
    jwt_refresh_manager,
    create_token_pair,
    refresh_access_token,
    decode_access_token,
    TokenPair,
    RefreshTokenData,
    ACCESS_TOKEN_EXPIRE_MINUTES,
    REFRESH_TOKEN_EXPIRE_DAYS,
)
from app.core.config import settings


class TestJWTRefreshManager:
    """Test JWT Refresh Manager."""
    
    @pytest.fixture
    def manager(self):
        """Create fresh manager."""
        return JWTRefreshManager()
    
    def test_create_access_token(self, manager):
        """Test creating access token."""
        token = manager.create_access_token(
            user_id="user-1",
            roles=["admin"],
            token_family="family-1",
        )
        
        assert token is not None
        
        # Decode and verify
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "user-1"
        assert payload["roles"] == ["admin"]
        assert payload["token_family"] == "family-1"
        assert payload["type"] == "access"
    
    @pytest.mark.asyncio
    async def test_create_refresh_token(self, manager):
        """Test creating refresh token."""
        token, token_data = await manager.create_refresh_token(
            user_id="user-1",
            token_family="family-1",
        )
        
        assert token is not None
        assert token_data.user_id == "user-1"
        assert token_data.token_family == "family-1"
        assert token_data.jti is not None
    
    @pytest.mark.asyncio
    async def test_create_token_pair(self, manager):
        """Test creating token pair."""
        token_pair = await manager.create_token_pair(
            user_id="user-1",
            roles=["admin"],
        )
        
        assert token_pair.access_token is not None
        assert token_pair.refresh_token is not None
        assert token_pair.token_type == "bearer"
        assert token_pair.expires_in == ACCESS_TOKEN_EXPIRE_MINUTES * 60
    
    @pytest.mark.asyncio
    async def test_refresh_access_token(self, manager):
        """Test refreshing access token."""
        # Create initial token pair
        token_pair = await manager.create_token_pair(
            user_id="user-1",
            roles=["admin"],
        )
        
        # Refresh
        new_pair = await manager.refresh_access_token(token_pair.refresh_token)
        
        assert new_pair is not None
        assert new_pair.access_token is not None
        assert new_pair.refresh_token is not None
        
        # Verify new access token
        payload = decode_access_token(new_pair.access_token)
        assert payload["sub"] == "user-1"
    
    @pytest.mark.asyncio
    async def test_refresh_token_rotation(self, manager):
        """Test that refresh token is rotated."""
        token_pair = await manager.create_token_pair(
            user_id="user-1",
            roles=["admin"],
        )
        
        old_refresh_token = token_pair.refresh_token
        new_pair = await manager.refresh_access_token(old_refresh_token)
        
        # New refresh token should be different
        assert new_pair.refresh_token != old_refresh_token
        
        # Old token should be blacklisted
        second_attempt = await manager.refresh_access_token(old_refresh_token)
        assert second_attempt is None  # Should fail
    
    @pytest.mark.asyncio
    async def test_refresh_invalid_token(self, manager):
        """Test refreshing with invalid token."""
        result = await manager.refresh_access_token("invalid-token")
        assert result is None
    
    @pytest.mark.asyncio
    async def test_refresh_expired_token(self, manager):
        """Test refreshing with expired token."""
        # Create expired token
        expired_token = jwt.encode(
            {
                "sub": "user-1",
                "type": "refresh",
                "jti": "expired-jti",
                "exp": datetime.utcnow() - timedelta(days=1),
            },
            settings.SECRET_KEY,
            algorithm="HS256"
        )
        
        result = await manager.refresh_access_token(expired_token)
        assert result is None
    
    def test_decode_access_token(self, manager):
        """Test decoding access token."""
        token = manager.create_access_token(
            user_id="user-1",
            roles=["admin"],
            token_family="family-1",
            extra_claims={"email": "test@example.com"},
        )
        
        payload = decode_access_token(token)
        
        assert payload is not None
        assert payload["sub"] == "user-1"
        assert payload["email"] == "test@example.com"
    
    def test_decode_access_token_invalid(self, manager):
        """Test decoding invalid token."""
        payload = decode_access_token("invalid-token")
        assert payload is None
    
    def test_decode_access_token_wrong_type(self, manager):
        """Test decoding token with wrong type."""
        token = jwt.encode(
            {
                "sub": "user-1",
                "type": "refresh",  # Wrong type
                "exp": datetime.utcnow() + timedelta(minutes=30),
            },
            settings.SECRET_KEY,
            algorithm="HS256"
        )
        
        payload = decode_access_token(token)
        assert payload is None
    
    @pytest.mark.asyncio
    async def test_revoke_refresh_token(self, manager):
        """Test revoking refresh token."""
        token_pair = await manager.create_token_pair(
            user_id="user-1",
            roles=["admin"],
        )
        
        # Revoke
        success = await manager.revoke_refresh_token(token_pair.refresh_token)
        assert success is True
        
        # Try to use revoked token
        result = await manager.refresh_access_token(token_pair.refresh_token)
        assert result is None
    
    @pytest.mark.asyncio
    async def test_token_family_preserved_on_refresh(self, manager):
        """Test that token family is preserved during refresh."""
        token_pair = await manager.create_token_pair(
            user_id="user-1",
            roles=["admin"],
        )
        
        # Get original family
        original_payload = jwt.decode(
            token_pair.refresh_token,
            settings.SECRET_KEY,
            algorithms=["HS256"]
        )
        original_family = original_payload["token_family"]
        
        # Refresh
        new_pair = await manager.refresh_access_token(token_pair.refresh_token)
        
        # Check family preserved
        new_payload = jwt.decode(
            new_pair.refresh_token,
            settings.SECRET_KEY,
            algorithms=["HS256"]
        )
        assert new_payload["token_family"] == original_family


class TestTokenConfiguration:
    """Test token configuration."""
    
    def test_access_token_expiry(self):
        """Test access token has correct expiry."""
        assert ACCESS_TOKEN_EXPIRE_MINUTES == 15
    
    def test_refresh_token_expiry(self):
        """Test refresh token has correct expiry."""
        assert REFRESH_TOKEN_EXPIRE_DAYS == 7


class TestConvenienceFunctions:
    """Test convenience functions."""
    
    @pytest.mark.asyncio
    async def test_create_token_pair_convenience(self):
        """Test create_token_pair convenience function."""
        token_pair = await create_token_pair(
            user_id="user-1",
            roles=["user"],
        )
        
        assert token_pair.access_token is not None
        assert token_pair.refresh_token is not None
    
    @pytest.mark.asyncio
    async def test_refresh_access_token_convenience(self):
        """Test refresh_access_token convenience function."""
        token_pair = await create_token_pair(
            user_id="user-1",
            roles=["user"],
        )
        
        new_pair = await refresh_access_token(token_pair.refresh_token)
        assert new_pair is not None
