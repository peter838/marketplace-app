"""
API Key Versioning and Rotation System

Provides versioned API keys with automatic rotation, graceful deprecation,
and usage tracking across versions.
"""
import hashlib
import hmac
import secrets
import uuid
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Optional, Dict, List
from dataclasses import dataclass, field

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class APIKeyVersionStatus(str, Enum):
    """Status of an API key version."""
    ACTIVE = "active"
    DEPRECATED = "deprecated"  # Still valid but will expire soon
    EXPIRED = "expired"
    REVOKED = "revoked"


@dataclass
class VersionedAPIKey:
    """Represents a versioned API key."""
    key_id: str
    version: int
    key_hash: str
    name: str
    owner_email: str
    permissions: List[str]
    status: APIKeyVersionStatus
    created_at: datetime
    expires_at: Optional[datetime]
    deprecated_at: Optional[datetime] = None
    rotated_from: Optional[str] = None  # Previous version key_id
    rotation_reason: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    usage_count: int = 0
    last_used_at: Optional[datetime] = None
    
    def to_dict(self, include_sensitive: bool = False) -> Dict[str, Any]:
        """Convert to dictionary."""
        result = {
            "key_id": self.key_id,
            "version": self.version,
            "name": self.name,
            "owner_email": self.owner_email,
            "permissions": self.permissions,
            "status": self.status.value,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "expires_at": self.expires_at.isoformat() if self.expires_at else None,
            "deprecated_at": self.deprecated_at.isoformat() if self.deprecated_at else None,
            "rotated_from": self.rotated_from,
            "rotation_reason": self.rotation_reason,
            "metadata": self.metadata,
            "usage_count": self.usage_count,
            "last_used_at": self.last_used_at.isoformat() if self.last_used_at else None,
        }
        if include_sensitive:
            result["key_hash"] = self.key_hash
        return result


class APIKeyVersionManager:
    """
    Manages versioned API keys with automatic rotation support.
    
    Features:
    - Version tracking for each key
    - Graceful rotation with overlap period
    - Automatic deprecation of old versions
    - Usage analytics per version
    """
    
    KEY_PREFIX = "ss_live_v"
    KEY_BYTES = 32
    DEFAULT_OVERLAP_DAYS = 7  # Old key remains valid for 7 days after rotation
    MAX_VERSIONS_PER_KEY = 5  # Keep max 5 versions per key name
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._keys: Dict[str, VersionedAPIKey] = {}
        self._version_counters: Dict[str, int] = {}  # name -> current version
    
    def generate_key(
        self,
        name: str,
        owner_email: str,
        permissions: List[str],
        expires_in_days: Optional[int] = 365,
        metadata: Optional[Dict[str, Any]] = None,
        rotated_from: Optional[str] = None,
        rotation_reason: Optional[str] = None,
    ) -> tuple[str, VersionedAPIKey]:
        """
        Generate a new versioned API key.
        
        Returns:
            Tuple of (raw_key, VersionedAPIKey)
        """
        # Determine version number
        version = self._version_counters.get(name, 0) + 1
        self._version_counters[name] = version
        
        # Generate key with version prefix
        random_bytes = secrets.token_bytes(self.KEY_BYTES)
        raw_key = f"{self.KEY_PREFIX}{version}_{random_bytes.hex()}"
        
        # Create key ID
        key_id = hashlib.sha256(raw_key.encode()).hexdigest()[:16]
        
        # Hash for storage
        key_hash = self._hash_key(raw_key)
        
        # Calculate timestamps
        created_at = datetime.utcnow()
        expires_at = None
        if expires_in_days:
            expires_at = created_at + timedelta(days=expires_in_days)
        
        # Create key object
        api_key = VersionedAPIKey(
            key_id=key_id,
            version=version,
            key_hash=key_hash,
            name=name,
            owner_email=owner_email,
            permissions=permissions,
            status=APIKeyVersionStatus.ACTIVE,
            created_at=created_at,
            expires_at=expires_at,
            rotated_from=rotated_from,
            rotation_reason=rotation_reason,
            metadata=metadata or {},
        )
        
        # Store
        self._store_key(api_key)
        
        # If this is a rotation, deprecate the old key
        if rotated_from:
            self._deprecate_key(rotated_from, reason=f"Rotated to {key_id}")
        
        # Clean up old versions
        self._cleanup_old_versions(name)
        
        logger.info(
            "Versioned API key generated",
            key_id=key_id,
            version=version,
            name=name,
            owner=owner_email,
            rotated_from=rotated_from,
        )
        
        return raw_key, api_key
    
    def validate_key(self, raw_key: str) -> Optional[VersionedAPIKey]:
        """
        Validate an API key and return its metadata.
        
        Also updates usage statistics.
        """
        # Parse version from key
        if not raw_key.startswith(self.KEY_PREFIX):
            logger.warning("Invalid key prefix")
            return None
        
        try:
            # Extract version number
            version_part = raw_key[len(self.KEY_PREFIX):].split("_")[0]
            version = int(version_part)
        except (ValueError, IndexError):
            logger.warning("Invalid key version format")
            return None
        
        # Calculate key ID
        key_id = hashlib.sha256(raw_key.encode()).hexdigest()[:16]
        
        # Retrieve key
        api_key = self._get_key(key_id)
        if not api_key:
            logger.warning("API key not found", key_id=key_id)
            return None
        
        # Verify version matches
        if api_key.version != version:
            logger.warning("Version mismatch", expected=api_key.version, got=version)
            return None
        
        # Check status
        if api_key.status == APIKeyVersionStatus.REVOKED:
            logger.warning("API key revoked", key_id=key_id)
            return None
        
        if api_key.status == APIKeyVersionStatus.EXPIRED:
            logger.warning("API key expired", key_id=key_id)
            return None
        
        # Check expiration
        if api_key.expires_at and datetime.utcnow() > api_key.expires_at:
            api_key.status = APIKeyVersionStatus.EXPIRED
            self._store_key(api_key)
            logger.warning("API key expired", key_id=key_id)
            return None
        
        # Check if deprecated but still within overlap period
        if api_key.status == APIKeyVersionStatus.DEPRECATED:
            if api_key.deprecated_at:
                overlap_end = api_key.deprecated_at + timedelta(days=self.DEFAULT_OVERLAP_DAYS)
                if datetime.utcnow() > overlap_end:
                    api_key.status = APIKeyVersionStatus.EXPIRED
                    self._store_key(api_key)
                    logger.warning("Deprecated key overlap period ended", key_id=key_id)
                    return None
                else:
                    logger.info("Using deprecated key within overlap period", key_id=key_id)
        
        # Verify hash
        expected_hash = self._hash_key(raw_key)
        if not hmac.compare_digest(api_key.key_hash, expected_hash):
            logger.warning("API key hash mismatch", key_id=key_id)
            return None
        
        # Update usage stats
        api_key.usage_count += 1
        api_key.last_used_at = datetime.utcnow()
        self._store_key(api_key)
        
        logger.debug("API key validated", key_id=key_id, version=version)
        return api_key
    
    def rotate_key(
        self,
        key_id: str,
        reason: str = "Scheduled rotation",
        overlap_days: int = 7,
    ) -> tuple[str, VersionedAPIKey]:
        """
        Rotate an API key to a new version.
        
        The old key remains valid for the overlap period.
        """
        old_key = self._get_key(key_id)
        if not old_key:
            raise ValueError(f"Key {key_id} not found")
        
        if old_key.status != APIKeyVersionStatus.ACTIVE:
            raise ValueError(f"Cannot rotate key with status {old_key.status}")
        
        # Generate new key
        raw_key, new_key = self.generate_key(
            name=old_key.name,
            owner_email=old_key.owner_email,
            permissions=old_key.permissions,
            expires_in_days=(old_key.expires_at - datetime.utcnow()).days if old_key.expires_at else 365,
            metadata={**old_key.metadata, "rotation_reason": reason},
            rotated_from=key_id,
            rotation_reason=reason,
        )
        
        logger.info(
            "API key rotated",
            old_key_id=key_id,
            new_key_id=new_key.key_id,
            version=new_key.version,
            overlap_days=overlap_days,
        )
        
        return raw_key, new_key
    
    def revoke_key(self, key_id: str, reason: str = "") -> bool:
        """Revoke an API key immediately."""
        api_key = self._get_key(key_id)
        if not api_key:
            return False
        
        api_key.status = APIKeyVersionStatus.REVOKED
        api_key.metadata["revoked_reason"] = reason
        api_key.metadata["revoked_at"] = datetime.utcnow().isoformat()
        
        self._store_key(api_key)
        
        logger.info("API key revoked", key_id=key_id, reason=reason)
        return True
    
    def list_key_versions(
        self,
        name: Optional[str] = None,
        owner_email: Optional[str] = None,
        status: Optional[APIKeyVersionStatus] = None,
    ) -> List[VersionedAPIKey]:
        """List API key versions with optional filtering."""
        keys = list(self._keys.values())
        
        if name:
            keys = [k for k in keys if k.name == name]
        
        if owner_email:
            keys = [k for k in keys if k.owner_email == owner_email]
        
        if status:
            keys = [k for k in keys if k.status == status]
        
        # Sort by version descending
        keys.sort(key=lambda k: k.version, reverse=True)
        
        return keys
    
    def get_key_analytics(self, key_id: str) -> Optional[Dict[str, Any]]:
        """Get usage analytics for a key."""
        api_key = self._get_key(key_id)
        if not api_key:
            return None
        
        return {
            "key_id": key_id,
            "version": api_key.version,
            "usage_count": api_key.usage_count,
            "last_used_at": api_key.last_used_at.isoformat() if api_key.last_used_at else None,
            "created_at": api_key.created_at.isoformat(),
            "days_since_creation": (datetime.utcnow() - api_key.created_at).days,
            "status": api_key.status.value,
        }
    
    def _hash_key(self, raw_key: str) -> str:
        """Hash an API key for secure storage."""
        secret = settings.ADMIN_API_KEY.encode()
        return hmac.new(secret, raw_key.encode(), hashlib.sha256).hexdigest()
    
    def _store_key(self, api_key: VersionedAPIKey) -> None:
        """Store API key in backend."""
        self._keys[api_key.key_id] = api_key
        if self._storage:
            self._storage.store_api_key(api_key)
    
    def _get_key(self, key_id: str) -> Optional[VersionedAPIKey]:
        """Retrieve API key from backend."""
        if key_id in self._keys:
            return self._keys[key_id]
        if self._storage:
            return self._storage.get_api_key(key_id)
        return None
    
    def _deprecate_key(self, key_id: str, reason: str = "") -> None:
        """Mark a key as deprecated."""
        api_key = self._get_key(key_id)
        if api_key and api_key.status == APIKeyVersionStatus.ACTIVE:
            api_key.status = APIKeyVersionStatus.DEPRECATED
            api_key.deprecated_at = datetime.utcnow()
            api_key.metadata["deprecation_reason"] = reason
            self._store_key(api_key)
            logger.info("API key deprecated", key_id=key_id, reason=reason)
    
    def _cleanup_old_versions(self, name: str) -> None:
        """Keep only the most recent MAX_VERSIONS_PER_KEY versions."""
        keys = [k for k in self._keys.values() if k.name == name]
        keys.sort(key=lambda k: k.version, reverse=True)
        
        if len(keys) > self.MAX_VERSIONS_PER_KEY:
            for old_key in keys[self.MAX_VERSIONS_PER_KEY:]:
                if old_key.status in (APIKeyVersionStatus.ACTIVE, APIKeyVersionStatus.DEPRECATED):
                    old_key.status = APIKeyVersionStatus.EXPIRED
                    self._store_key(old_key)
                    logger.info("Old key version expired", key_id=old_key.key_id, version=old_key.version)


# Global instance
api_key_version_manager = APIKeyVersionManager()
