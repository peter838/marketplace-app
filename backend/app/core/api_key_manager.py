"""
API Key Management System for Third-Party Integrations

Provides secure API key generation, validation, and management for external developers.
"""
import secrets
import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from enum import Enum
import json

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class APIKeyPermission(str, Enum):
    """API key permission scopes."""
    READ_APPS = "read:apps"
    READ_CATEGORIES = "read:categories"
    READ_ANALYTICS = "read:analytics"
    WRITE_APPS = "write:apps"
    ADMIN = "admin"


class APIKeyStatus(str, Enum):
    """API key status."""
    ACTIVE = "active"
    REVOKED = "revoked"
    EXPIRED = "expired"
    SUSPENDED = "suspended"


@dataclass
class APIKey:
    """API Key data model."""
    key_id: str
    key_hash: str
    name: str
    owner_email: str
    permissions: List[str]
    status: str
    created_at: datetime
    expires_at: Optional[datetime]
    last_used_at: Optional[datetime]
    rate_limit: int  # requests per minute
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary (excludes sensitive data)."""
        return {
            "key_id": self.key_id,
            "name": self.name,
            "owner_email": self.owner_email,
            "permissions": self.permissions,
            "status": self.status,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
            "rate_limit": self.rate_limit,
            "metadata": self.metadata,
        }


class APIKeyManager:
    """
    Manages API keys for third-party integrations.
    
    Features:
    - Secure key generation with high entropy
    - Key hashing for storage (never store raw keys)
    - Permission-based access control
    - Rate limiting per key
    - Key rotation support
    - Audit logging
    """
    
    def __init__(self, storage_backend=None):
        """Initialize with optional storage backend."""
        self._storage = storage_backend
        self._key_prefix = "ss_live_"  # SourceSage live key prefix
        self._key_bytes = 32  # 256 bits of entropy
    
    def generate_key(
        self,
        name: str,
        owner_email: str,
        permissions: List[str],
        expires_in_days: Optional[int] = 365,
        rate_limit: int = 100,
        metadata: Optional[Dict[str, Any]] = None
    ) -> tuple[str, APIKey]:
        """
        Generate a new API key.
        
        Returns:
            Tuple of (raw_key, APIKey_object)
            IMPORTANT: Raw key is only returned once - store it securely!
        """
        # Generate cryptographically secure random key
        random_bytes = secrets.token_bytes(self._key_bytes)
        raw_key = self._key_prefix + random_bytes.hex()
        
        # Create key ID from hash (for lookup without storing full key)
        key_id = hashlib.sha256(raw_key.encode()).hexdigest()[:16]
        
        # Hash the key for storage (use HMAC with secret)
        key_hash = self._hash_key(raw_key)
        
        # Calculate expiration
        created_at = datetime.utcnow()
        expires_at = None
        if expires_in_days:
            expires_at = created_at + timedelta(days=expires_in_days)
        
        # Create API key object
        api_key = APIKey(
            key_id=key_id,
            key_hash=key_hash,
            name=name,
            owner_email=owner_email,
            permissions=permissions,
            status=APIKeyStatus.ACTIVE,
            created_at=created_at,
            expires_at=expires_at,
            last_used_at=None,
            rate_limit=rate_limit,
            metadata=metadata or {},
        )
        
        # Store in backend
        self._store_key(api_key)
        
        logger.info(
            "API key generated",
            key_id=key_id,
            owner=owner_email,
            permissions=permissions,
        )
        
        return raw_key, api_key
    
    def validate_key(self, raw_key: str) -> Optional[APIKey]:
        """
        Validate an API key.
        
        Returns:
            APIKey if valid, None otherwise
        """
        if not raw_key.startswith(self._key_prefix):
            logger.warning("Invalid key prefix")
            return None
        
        # Calculate key ID for lookup
        key_id = hashlib.sha256(raw_key.encode()).hexdigest()[:16]
        
        # Retrieve key from storage
        api_key = self._get_key(key_id)
        if not api_key:
            logger.warning("API key not found", key_id=key_id)
            return None
        
        # Check status
        if api_key.status != APIKeyStatus.ACTIVE:
            logger.warning(
                "API key not active",
                key_id=key_id,
                status=api_key.status,
            )
            return None
        
        # Check expiration
        if api_key.expires_at and datetime.utcnow() > api_key.expires_at:
            api_key.status = APIKeyStatus.EXPIRED
            self._store_key(api_key)
            logger.warning("API key expired", key_id=key_id)
            return None
        
        # Verify key hash
        expected_hash = self._hash_key(raw_key)
        if not hmac.compare_digest(api_key.key_hash, expected_hash):
            logger.warning("API key hash mismatch", key_id=key_id)
            return None
        
        # Update last used
        api_key.last_used_at = datetime.utcnow()
        self._store_key(api_key)
        
        logger.debug("API key validated", key_id=key_id)
        return api_key
    
    def check_permission(self, api_key: APIKey, required_permission: str) -> bool:
        """Check if API key has required permission."""
        if APIKeyPermission.ADMIN in api_key.permissions:
            return True
        return required_permission in api_key.permissions
    
    def revoke_key(self, key_id: str, reason: str = "") -> bool:
        """Revoke an API key."""
        api_key = self._get_key(key_id)
        if not api_key:
            return False
        
        api_key.status = APIKeyStatus.REVOKED
        api_key.metadata["revoked_reason"] = reason
        api_key.metadata["revoked_at"] = datetime.utcnow().isoformat()
        
        self._store_key(api_key)
        
        logger.info("API key revoked", key_id=key_id, reason=reason)
        return True
    
    def rotate_key(self, key_id: str) -> tuple[str, APIKey]:
        """
        Rotate an API key (revoke old, generate new with same permissions).
        
        Returns:
            Tuple of (new_raw_key, new_APIKey)
        """
        old_key = self._get_key(key_id)
        if not old_key:
            raise ValueError(f"Key {key_id} not found")
        
        # Generate new key with same settings
        raw_key, new_key = self.generate_key(
            name=old_key.name,
            owner_email=old_key.owner_email,
            permissions=old_key.permissions,
            rate_limit=old_key.rate_limit,
            metadata={**old_key.metadata, "rotated_from": key_id},
        )
        
        # Revoke old key
        self.revoke_key(key_id, reason="Rotated")
        
        logger.info("API key rotated", old_key_id=key_id, new_key_id=new_key.key_id)
        return raw_key, new_key
    
    def list_keys(self, owner_email: Optional[str] = None) -> List[APIKey]:
        """List API keys, optionally filtered by owner."""
        # This would query the database
        # For now, return empty list (implement with actual storage)
        return []
    
    def _hash_key(self, raw_key: str) -> str:
        """Hash an API key for secure storage."""
        # Use HMAC with admin API key as secret
        secret = settings.ADMIN_API_KEY.encode()
        return hmac.new(secret, raw_key.encode(), hashlib.sha256).hexdigest()
    
    def _store_key(self, api_key: APIKey) -> None:
        """Store API key in backend."""
        if self._storage:
            self._storage.store_api_key(api_key)
        else:
            # TODO: Implement Supabase storage
            pass
    
    def _get_key(self, key_id: str) -> Optional[APIKey]:
        """Retrieve API key from backend."""
        if self._storage:
            return self._storage.get_api_key(key_id)
        # TODO: Implement Supabase retrieval
        return None


# Global instance
api_key_manager = APIKeyManager()
