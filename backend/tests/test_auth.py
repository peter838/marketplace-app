"""
Tests for Authentication utilities
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch, AsyncMock

from fastapi import HTTPException
from jose import jwt

from app.core.auth import (
    create_access_token,
    verify_token,
    decode_token_without_verification,
    get_current_user,
    get_current_user_optional,
    require_admin,
    verify_admin_signature,
    security,
    api_key_header,
)
from app.core.config import settings


class TestCreateAccessToken:
    """Test JWT token creation"""
    
    def test_create_access_token_default_expiry(self):
        """Test creating token with default expiration"""
        data = {"sub": "user123", "email": "test@example.com"}
        token = create_access_token(data)
        
        # Decode and verify
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "user123"
        assert payload["email"] == "test@example.com"
        assert payload["type"] == "access"
        assert "exp" in payload
        assert "iat" in payload
        assert "jti" in payload
    
    def test_create_access_token_custom_expiry(self):
        """Test creating token with custom expiration"""
        data = {"sub": "user123"}
        expires = timedelta(hours=2)
        token = create_access_token(data, expires_delta=expires)
        
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["sub"] == "user123"
        assert payload["type"] == "access"
    
    def test_create_access_token_custom_type(self):
        """Test creating token with custom type"""
        data = {"sub": "user123"}
        token = create_access_token(data, token_type="refresh")
        
        payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
        assert payload["type"] == "refresh"
    
    def test_create_access_token_adds_jti(self):
        """Test that token includes unique JTI"""
        data = {"sub": "user123"}
        token1 = create_access_token(data)
        token2 = create_access_token(data)
        
        payload1 = jwt.decode(token1, settings.SECRET_KEY, algorithms=["HS256"])
        payload2 = jwt.decode(token2, settings.SECRET_KEY, algorithms=["HS256"])
        
        assert payload1["jti"] != payload2["jti"]


class TestVerifyToken:
    """Test token verification"""
    
    def test_verify_valid_token(self):
        """Test verifying a valid token"""
        data = {"sub": "user123", "type": "access"}
        token = create_access_token(data)
        
        payload = verify_token(token)
        assert payload is not None
        assert payload["sub"] == "user123"
    
    def test_verify_invalid_token(self):
        """Test verifying an invalid token"""
        result = verify_token("invalid.token.here")
        assert result is None
    
    def test_verify_token_wrong_type(self):
        """Test verifying token with wrong type"""
        data = {"sub": "user123", "type": "refresh"}
        token = create_access_token(data, token_type="refresh")
        
        # Try to verify as access token
        result = verify_token(token, token_type="access")
        assert result is None
    
    def test_verify_token_correct_type(self):
        """Test verifying token with correct type"""
        data = {"sub": "user123", "type": "refresh"}
        token = create_access_token(data, token_type="refresh")
        
        result = verify_token(token, token_type="refresh")
        assert result is not None
        assert result["sub"] == "user123"
    
    def test_verify_expired_token(self):
        """Test verifying an expired token"""
        # Create token that expired 1 hour ago
        data = {"sub": "user123", "type": "access"}
        expired_time = datetime.utcnow() - timedelta(hours=1)
        to_encode = data.copy()
        to_encode.update({
            "exp": expired_time,
            "iat": expired_time - timedelta(minutes=30),
            "type": "access",
        })
        expired_token = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
        
        result = verify_token(expired_token)
        assert result is None


class TestDecodeTokenWithoutVerification:
    """Test decoding token without verification"""
    
    def test_decode_without_verification(self):
        """Test decoding token without signature verification"""
        data = {"sub": "user123", "type": "access"}
        token = create_access_token(data)
        
        payload = decode_token_without_verification(token)
        assert payload is not None
        assert payload["sub"] == "user123"
    
    def test_decode_expired_token(self):
        """Test decoding expired token without verification"""
        # Create expired token
        data = {"sub": "user123", "type": "access"}
        expired_time = datetime.utcnow() - timedelta(hours=1)
        to_encode = data.copy()
        to_encode.update({
            "exp": expired_time,
            "iat": expired_time - timedelta(minutes=30),
            "type": "access",
        })
        expired_token = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
        
        # Should still decode even though expired
        payload = decode_token_without_verification(expired_token)
        assert payload is not None
        assert payload["sub"] == "user123"
    
    def test_decode_invalid_token(self):
        """Test decoding invalid token"""
        result = decode_token_without_verification("invalid.token")
        assert result is None


class TestGetCurrentUser:
    """Test get_current_user dependency"""
    
    @pytest.mark.asyncio
    async def test_get_current_user_success(self):
        """Test successful user retrieval"""
        data = {"sub": "user123", "email": "test@example.com"}
        token = create_access_token(data)
        
        credentials = MagicMock()
        credentials.credentials = token
        
        user = await get_current_user(credentials)
        assert user["sub"] == "user123"
        assert user["email"] == "test@example.com"
    
    @pytest.mark.asyncio
    async def test_get_current_user_no_credentials(self):
        """Test error when no credentials provided"""
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(None)
        
        assert exc_info.value.status_code == 401
        assert "Authentication required" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_current_user_invalid_token(self):
        """Test error with invalid token"""
        credentials = MagicMock()
        credentials.credentials = "invalid.token.here"
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials)
        
        assert exc_info.value.status_code == 401
        assert "Invalid or expired" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_current_user_missing_sub(self):
        """Test error when token missing sub claim"""
        # Create token without sub
        to_encode = {"email": "test@example.com", "type": "access"}
        to_encode.update({
            "exp": datetime.utcnow() + timedelta(hours=1),
            "iat": datetime.utcnow(),
        })
        token = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
        
        credentials = MagicMock()
        credentials.credentials = token
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials)
        
        assert exc_info.value.status_code == 401
        assert "Invalid token format" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_get_current_user_expired_token(self):
        """Test error with expired token"""
        # Create expired token
        expired_time = datetime.utcnow() - timedelta(hours=1)
        to_encode = {"sub": "user123", "type": "access"}
        to_encode.update({
            "exp": expired_time,
            "iat": expired_time - timedelta(minutes=30),
        })
        expired_token = jwt.encode(to_encode, settings.SECRET_KEY, algorithm="HS256")
        
        credentials = MagicMock()
        credentials.credentials = expired_token
        
        with pytest.raises(HTTPException) as exc_info:
            await get_current_user(credentials)
        
        assert exc_info.value.status_code == 401


class TestGetCurrentUserOptional:
    """Test get_current_user_optional dependency"""
    
    @pytest.mark.asyncio
    async def test_get_current_user_optional_with_valid_token(self):
        """Test optional user with valid token"""
        data = {"sub": "user123"}
        token = create_access_token(data)
        
        credentials = MagicMock()
        credentials.credentials = token
        
        user = await get_current_user_optional(credentials)
        assert user is not None
        assert user["sub"] == "user123"
    
    @pytest.mark.asyncio
    async def test_get_current_user_optional_no_credentials(self):
        """Test optional user with no credentials"""
        user = await get_current_user_optional(None)
        assert user is None
    
    @pytest.mark.asyncio
    async def test_get_current_user_optional_invalid_token(self):
        """Test optional user with invalid token returns None"""
        credentials = MagicMock()
        credentials.credentials = "invalid.token"
        
        user = await get_current_user_optional(credentials)
        assert user is None


class TestRequireAdmin:
    """Test require_admin dependency"""
    
    @pytest.mark.asyncio
    async def test_require_admin_success(self):
        """Test successful admin access"""
        data = {"sub": "admin123", "role": "admin"}
        token = create_access_token(data)
        
        credentials = MagicMock()
        credentials.credentials = token
        
        user = await require_admin(credentials)
        assert user["role"] == "admin"
    
    @pytest.mark.asyncio
    async def test_require_admin_not_admin(self):
        """Test error when user is not admin"""
        data = {"sub": "user123", "role": "user"}
        token = create_access_token(data)
        
        credentials = MagicMock()
        credentials.credentials = token
        
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(credentials)
        
        assert exc_info.value.status_code == 403
        assert "Admin access required" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_require_admin_no_role(self):
        """Test error when user has no role"""
        data = {"sub": "user123"}
        token = create_access_token(data)
        
        credentials = MagicMock()
        credentials.credentials = token
        
        with pytest.raises(HTTPException) as exc_info:
            await require_admin(credentials)
        
        assert exc_info.value.status_code == 403


class TestVerifyAdminSignature:
    """Test verify_admin_signature dependency"""
    
    @pytest.mark.asyncio
    async def test_verify_admin_signature_success(self):
        """Test successful admin signature verification"""
        credentials = MagicMock()
        credentials.credentials = settings.ADMIN_API_KEY
        
        result = await verify_admin_signature(credentials)
        assert result["role"] == "admin"
        assert result["auth_method"] == "api_key"
    
    @pytest.mark.asyncio
    async def test_verify_admin_signature_no_credentials(self):
        """Test error when no credentials"""
        with pytest.raises(HTTPException) as exc_info:
            await verify_admin_signature(None)
        
        assert exc_info.value.status_code == 401
        assert "API key required" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_verify_admin_signature_invalid_key(self):
        """Test error with invalid API key"""
        credentials = MagicMock()
        credentials.credentials = "wrong-api-key"
        
        with pytest.raises(HTTPException) as exc_info:
            await verify_admin_signature(credentials)
        
        assert exc_info.value.status_code == 401
        assert "Invalid API key" in str(exc_info.value.detail)
    
    @pytest.mark.asyncio
    async def test_verify_admin_signature_with_valid_signature(self):
        """Test verification with valid signature"""
        from app.core.security import request_signer
        
        api_key = settings.ADMIN_API_KEY
        signature = request_signer.generate_signature(api_key)
        
        credentials = MagicMock()
        credentials.credentials = api_key
        
        result = await verify_admin_signature(credentials, signature=signature)
        assert result["role"] == "admin"
    
    @pytest.mark.asyncio
    async def test_verify_admin_signature_with_invalid_signature(self):
        """Test error with invalid signature"""
        credentials = MagicMock()
        credentials.credentials = settings.ADMIN_API_KEY
        
        with pytest.raises(HTTPException) as exc_info:
            await verify_admin_signature(credentials, signature="invalid-sig")
        
        assert exc_info.value.status_code == 401
        assert "Invalid or expired signature" in str(exc_info.value.detail)


class TestSecuritySchemes:
    """Test security scheme exports"""
    
    def test_security_scheme_exists(self):
        """Test that security scheme is exported"""
        assert security is not None
        assert security.auto_error is False
    
    def test_api_key_header_scheme_exists(self):
        """Test that api_key_header scheme is exported"""
        assert api_key_header is not None
        assert api_key_header.auto_error is False
