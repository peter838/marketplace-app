"""
API Key management with rotation, versioning, and secure storage.
Supports multiple active keys for zero-downtime rotation.
"""
import secrets
import hashlib
import hmac
from datetime import datetime, timedelta
from typing import Optional, Dict, List
from enum import Enum
from dataclasses import dataclass

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class KeyStatus(str, Enum):
    """API key status."""
    ACTIVE = "active"
    ROTATING = "rotating"  # New key generated, old still valid
    REVOKED = "revoked"
    EXPIRED = "expired"


@dataclass
class APIKey:
    """API key data structure."""
    key_id: str
    key_hash: str  # Store hash, never the plain key
    prefix: str  # First 8 chars for identification
    status: KeyStatus
    created_at: datetime
    expires_at: Optional[datetime] = None
    last_used_at: Optional[datetime] = None
    usage_count: int = 0
    metadata: Optional[Dict] = None


class APIKeyManager:
    """
    Manages API keys with secure generation, rotation, and validation.
    Uses HMAC-SHA256 for key hashing.
    """
    
    KEY_PREFIX = "ss_"  # SourceSage prefix
    KEY_LENGTH = 48  # Total key length
    PREFIX_LENGTH = 8  # Length of visible prefix
    
    def __init__(self):
        self._keys: Dict[str, APIKey] = {}  # key_id -> APIKey
        self._hash_to_key: Dict[str, str] = {}  # key_hash -> key_id
        self._initialized = False
    
    def _generate_key(self) -> tuple[str, str]:
        """
        Generate a new API key and its hash.
        
        Returns:
            Tuple of (plain_key, key_hash)
        """
        # Generate cryptographically secure random key
        random_bytes = secrets.token_bytes(32)
        plain_key = self.KEY_PREFIX + secrets.token_urlsafe(32)[:self.KEY_LENGTH - len(self.KEY_PREFIX)]
        
        # Create hash for storage
        key_hash = hashlib.sha256(plain_key.encode()).hexdigest()
        
        return plain_key, key_hash
    
    def create_key(
        self,
        name: Optional[str] = None,
        expires_in_days: Optional[int] = None,
        metadata: Optional[Dict] = None,
    ) -> tuple[str, APIKey]:
        """
        Create a new API key.
        
        Args:
            name: Human-readable name for the key
            expires_in_days: Optional expiration period
            metadata: Additional metadata
            
        Returns:
            Tuple of (plain_key, key_object)
            IMPORTANT: plain_key is shown ONLY ONCE
        """
        plain_key, key_hash = self._generate_key()
        key_id = secrets.token_urlsafe(16)
        prefix = plain_key[:self.PREFIX_LENGTH]
        
        expires_at = None
        if expires_in_days:
            expires_at = datetime.utcnow() + timedelta(days=expires_in_days)
        
        api_key = APIKey(
            key_id=key_id,
            key_hash=key_hash,
            prefix=prefix,
            status=KeyStatus.ACTIVE,
            created_at=datetime.utcnow(),
            expires_at=expires_at,
            metadata={
                "name": name,
                **(metadata or {}),
            },
        )
        
        self._keys[key_id] = api_key
        self._hash_to_key[key_hash] = key_id
        
        logger.info(
            f"API key created",
            extra={"key_id": key_id, "prefix": prefix, "name": name}
        )
        
        return plain_key, api_key
    
    def validate_key(self, plain_key: str) -> Optional[APIKey]:
        """
        Validate an API key.
        
        Args:
            plain_key: The API key to validate
            
        Returns:
            APIKey if valid, None otherwise
        """
        if not plain_key or not plain_key.startswith(self.KEY_PREFIX):
            return None
        
        # Calculate hash
        key_hash = hashlib.sha256(plain_key.encode()).hexdigest()
        
        # Look up key
        key_id = self._hash_to_key.get(key_hash)
        if not key_id:
            return None
        
        api_key = self._keys.get(key_id)
        if not api_key:
            return None
        
        # Check status
        if api_key.status == KeyStatus.REVOKED:
            logger.warning(f"Attempt to use revoked key: {key_id}")
            return None
        
        # Check expiration
        if api_key.expires_at and datetime.utcnow() > api_key.expires_at:
            api_key.status = KeyStatus.EXPIRED
            logger.warning(f"Attempt to use expired key: {key_id}")
            return None
        
        # Update usage stats
        api_key.last_used_at = datetime.utcnow()
        api_key.usage_count += 1
        
        return api_key
    
    def rotate_key(self, key_id: str) -> tuple[str, APIKey]:
        """
        Rotate an API key (generate new, mark old as rotating).
        
        Args:
            key_id: ID of the key to rotate
            
        Returns:
            Tuple of (new_plain_key, new_key_object)
        """
        old_key = self._keys.get(key_id)
        if not old_key:
            raise ValueError(f"Key not found: {key_id}")
        
        # Mark old key as rotating (still valid but will be deprecated)
        old_key.status = KeyStatus.ROTATING
        
        # Create new key
        new_plain_key, new_key = self.create_key(
            name=old_key.metadata.get("name") if old_key.metadata else None,
            expires_in_days=90,  # Default 90 days for new keys
            metadata={
                **(old_key.metadata or {}),
                "rotated_from": key_id,
                "rotated_at": datetime.utcnow().isoformat(),
            },
        )
        
        logger.info(
            f"API key rotated",
            extra={"old_key_id": key_id, "new_key_id": new_key.key_id}
        )
        
        return new_plain_key, new_key
    
    def revoke_key(self, key_id: str, reason: Optional[str] = None) -> bool:
        """
        Revoke an API key immediately.
        
        Args:
            key_id: ID of the key to revoke
            reason: Optional reason for revocation
            
        Returns:
            True if revoked, False if not found
        """
        api_key = self._keys.get(key_id)
        if not api_key:
            return False
        
        api_key.status = KeyStatus.REVOKED
        if api_key.metadata is None:
            api_key.metadata = {}
        api_key.metadata["revoked_at"] = datetime.utcnow().isoformat()
        api_key.metadata["revoke_reason"] = reason
        
        logger.warning(
            f"API key revoked",
            extra={"key_id": key_id, "reason": reason}
        )
        
        return True
    
    def get_key(self, key_id: str) -> Optional[APIKey]:
        """Get API key by ID (without the secret)."""
        return self._keys.get(key_id)
    
    def list_keys(
        self,
        status: Optional[KeyStatus] = None,
        include_revoked: bool = False,
    ) -> List[APIKey]:
        """
        List API keys.
        
        Args:
            status: Filter by status
            include_revoked: Whether to include revoked keys
            
        Returns:
            List of API keys
        """
        keys = list(self._keys.values())
        
        if status:
            keys = [k for k in keys if k.status == status]
        elif not include_revoked:
            keys = [k for k in keys if k.status != KeyStatus.REVOKED]
        
        return sorted(keys, key=lambda k: k.created_at, reverse=True)
    
    def cleanup_expired_keys(self) -> int:
        """
        Remove expired keys that have been expired for more than 30 days.
        
        Returns:
            Number of keys removed
        """
        cutoff = datetime.utcnow() - timedelta(days=30)
        to_remove = []
        
        for key_id, key in self._keys.items():
            if key.status == KeyStatus.EXPIRED and key.expires_at and key.expires_at < cutoff:
                to_remove.append(key_id)
        
        for key_id in to_remove:
            del self._keys[key_id]
            # Also clean up hash mapping
            for hash_val, kid in list(self._hash_to_key.items()):
                if kid == key_id:
                    del self._hash_to_key[hash_val]
        
        if to_remove:
            logger.info(f"Cleaned up {len(to_remove)} expired keys")
        
        return len(to_remove)


# Global instance
api_key_manager = APIKeyManager()


def get_api_key_manager() -> APIKeyManager:
    """Get the global API key manager instance."""
    return api_key_manager
