"""
Feature Flags System for App Marketplace

Provides dynamic feature toggling, A/B testing support, and gradual rollouts.
"""
import hashlib
import json
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Callable, Dict, List, Optional, Set
from functools import wraps

from app.core.cache import get_cache
from app.core.logging import get_logger

logger = get_logger(__name__)


class FeatureFlagType(Enum):
    """Types of feature flags."""
    BOOLEAN = "boolean"  # Simple on/off
    PERCENTAGE = "percentage"  # Gradual rollout
    USER_SEGMENT = "user_segment"  # Target specific users
    A_B_TEST = "a_b_test"  # A/B testing
    TIME_BASED = "time_based"  # Time-windowed features


@dataclass
class FeatureFlag:
    """Feature flag configuration."""
    name: str
    flag_type: FeatureFlagType
    enabled: bool = False
    description: str = ""
    
    # For PERCENTAGE type
    rollout_percentage: int = 0  # 0-100
    
    # For USER_SEGMENT type
    allowed_user_ids: Set[str] = field(default_factory=set)
    allowed_roles: Set[str] = field(default_factory=set)
    
    # For A_B_TEST type
    variants: Dict[str, Any] = field(default_factory=dict)
    
    # For TIME_BASED type
    start_time: Optional[float] = None
    end_time: Optional[float] = None
    
    # Metadata
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    created_by: str = "system"
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary for serialization."""
        return {
            "name": self.name,
            "flag_type": self.flag_type.value,
            "enabled": self.enabled,
            "description": self.description,
            "rollout_percentage": self.rollout_percentage,
            "allowed_user_ids": list(self.allowed_user_ids),
            "allowed_roles": list(self.allowed_roles),
            "variants": self.variants,
            "start_time": self.start_time,
            "end_time": self.end_time,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "created_by": self.created_by,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "FeatureFlag":
        """Create from dictionary."""
        return cls(
            name=data["name"],
            flag_type=FeatureFlagType(data["flag_type"]),
            enabled=data["enabled"],
            description=data.get("description", ""),
            rollout_percentage=data.get("rollout_percentage", 0),
            allowed_user_ids=set(data.get("allowed_user_ids", [])),
            allowed_roles=set(data.get("allowed_roles", [])),
            variants=data.get("variants", {}),
            start_time=data.get("start_time"),
            end_time=data.get("end_time"),
            created_at=data.get("created_at", time.time()),
            updated_at=data.get("updated_at", time.time()),
            created_by=data.get("created_by", "system"),
        )


class FeatureFlagManager:
    """Manager for feature flags with caching and persistence."""
    
    CACHE_PREFIX = "feature_flag:"
    CACHE_TTL = 300  # 5 minutes
    
    def __init__(self):
        self._local_cache: Dict[str, FeatureFlag] = {}
        self._cache_initialized = False
    
    def _get_cache_key(self, flag_name: str) -> str:
        """Generate cache key for flag."""
        return f"{self.CACHE_PREFIX}{flag_name}"
    
    def _get_all_flags_key(self) -> str:
        """Cache key for all flags list."""
        return f"{self.CACHE_PREFIX}all_flags"
    
    async def _load_from_cache(self, flag_name: str) -> Optional[FeatureFlag]:
        """Load flag from cache."""
        try:
            cache = get_cache()
            cached = await cache.get(self._get_cache_key(flag_name))
            if cached:
                return FeatureFlag.from_dict(cached)
        except Exception as e:
            logger.warning("Failed to load flag from cache", flag=flag_name, error=str(e))
        return None
    
    async def _save_to_cache(self, flag: FeatureFlag) -> None:
        """Save flag to cache."""
        try:
            cache = get_cache()
            await cache.set(
                self._get_cache_key(flag.name),
                flag.to_dict(),
                ttl=self.CACHE_TTL
            )
        except Exception as e:
            logger.warning("Failed to save flag to cache", flag=flag.name, error=str(e))
    
    async def _invalidate_cache(self, flag_name: str) -> None:
        """Invalidate flag cache."""
        try:
            cache = get_cache()
            await cache.delete(self._get_cache_key(flag_name))
            await cache.delete(self._get_all_flags_key())
        except Exception as e:
            logger.warning("Failed to invalidate cache", flag=flag_name, error=str(e))
    
    def _is_in_rollout(self, user_id: str, percentage: int) -> bool:
        """Check if user is in rollout percentage using consistent hashing."""
        hash_input = f"{user_id}:feature_rollout"
        hash_value = int(hashlib.md5(hash_input.encode()).hexdigest(), 16)
        user_percentage = hash_value % 100
        return user_percentage < percentage
    
    def _get_variant_for_user(self, user_id: str, variants: Dict[str, Any]) -> str:
        """Get A/B test variant for user using consistent hashing."""
        if not variants:
            return "control"
        
        variant_names = sorted(variants.keys())
        hash_input = f"{user_id}:ab_test"
        hash_value = int(hashlib.md5(hash_input.encode()).hexdigest(), 16)
        variant_index = hash_value % len(variant_names)
        return variant_names[variant_index]
    
    async def create_flag(
        self,
        name: str,
        flag_type: FeatureFlagType,
        enabled: bool = False,
        description: str = "",
        **kwargs
    ) -> FeatureFlag:
        """Create a new feature flag."""
        flag = FeatureFlag(
            name=name,
            flag_type=flag_type,
            enabled=enabled,
            description=description,
            **kwargs
        )
        
        # Save to cache
        await self._save_to_cache(flag)
        
        logger.info(
            "Feature flag created",
            flag_name=name,
            flag_type=flag_type.value,
            enabled=enabled
        )
        
        return flag
    
    async def get_flag(self, name: str) -> Optional[FeatureFlag]:
        """Get feature flag by name."""
        # Try cache first
        flag = await self._load_from_cache(name)
        if flag:
            return flag
        
        return None
    
    async def update_flag(self, name: str, **updates) -> Optional[FeatureFlag]:
        """Update feature flag."""
        flag = await self.get_flag(name)
        if not flag:
            return None
        
        # Update fields
        for key, value in updates.items():
            if hasattr(flag, key):
                setattr(flag, key, value)
        
        flag.updated_at = time.time()
        
        # Save and invalidate cache
        await self._save_to_cache(flag)
        await self._invalidate_cache(name)
        
        logger.info("Feature flag updated", flag_name=name, updates=list(updates.keys()))
        
        return flag
    
    async def delete_flag(self, name: str) -> bool:
        """Delete feature flag."""
        await self._invalidate_cache(name)
        logger.info("Feature flag deleted", flag_name=name)
        return True
    
    async def is_enabled(
        self,
        flag_name: str,
        user_id: Optional[str] = None,
        user_roles: Optional[List[str]] = None,
        context: Optional[Dict[str, Any]] = None
    ) -> bool:
        """Check if feature is enabled for user."""
        flag = await self.get_flag(flag_name)
        
        if not flag:
            # Default to disabled if flag doesn't exist
            return False
        
        # Check basic enabled status
        if not flag.enabled:
            return False
        
        context = context or {}
        user_roles = user_roles or []
        
        # Handle different flag types
        if flag.flag_type == FeatureFlagType.BOOLEAN:
            return flag.enabled
        
        elif flag.flag_type == FeatureFlagType.PERCENTAGE:
            if user_id is None:
                # Without user_id, use global percentage
                return flag.rollout_percentage >= 100
            return self._is_in_rollout(user_id, flag.rollout_percentage)
        
        elif flag.flag_type == FeatureFlagType.USER_SEGMENT:
            if user_id and user_id in flag.allowed_user_ids:
                return True
            if any(role in flag.allowed_roles for role in user_roles):
                return True
            return False
        
        elif flag.flag_type == FeatureFlagType.TIME_BASED:
            now = time.time()
            if flag.start_time and now < flag.start_time:
                return False
            if flag.end_time and now > flag.end_time:
                return False
            return True
        
        elif flag.flag_type == FeatureFlagType.A_B_TEST:
            # A/B tests are always "enabled" but return different variants
            return flag.enabled
        
        return flag.enabled
    
    async def get_variant(
        self,
        flag_name: str,
        user_id: str,
        default: str = "control"
    ) -> str:
        """Get A/B test variant for user."""
        flag = await self.get_flag(flag_name)
        
        if not flag or flag.flag_type != FeatureFlagType.A_B_TEST:
            return default
        
        if not flag.enabled:
            return default
        
        return self._get_variant_for_user(user_id, flag.variants)
    
    async def get_variant_value(
        self,
        flag_name: str,
        user_id: str,
        default: Any = None
    ) -> Any:
        """Get A/B test variant value for user."""
        variant = await self.get_variant(flag_name, user_id)
        flag = await self.get_flag(flag_name)
        
        if not flag or not flag.variants:
            return default
        
        return flag.variants.get(variant, default)
    
    async def list_flags(self) -> List[FeatureFlag]:
        """List all feature flags."""
        # This would typically query a database
        # For now, return empty list
        return []
    
    async def get_enabled_features(
        self,
        user_id: Optional[str] = None,
        user_roles: Optional[List[str]] = None
    ) -> Dict[str, Any]:
        """Get all enabled features for user."""
        flags = await self.list_flags()
        enabled = {}
        
        for flag in flags:
            is_enabled = await self.is_enabled(flag.name, user_id, user_roles)
            if is_enabled:
                if flag.flag_type == FeatureFlagType.A_B_TEST:
                    enabled[flag.name] = await self.get_variant(flag.name, user_id or "anonymous")
                else:
                    enabled[flag.name] = True
        
        return enabled


# Global feature flag manager
feature_flag_manager = FeatureFlagManager()


# Decorator for feature-gated functions
def feature_required(flag_name: str, fallback: Optional[Callable] = None):
    """Decorator to require a feature flag for function execution."""
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            is_enabled = await feature_flag_manager.is_enabled(flag_name)
            if not is_enabled:
                if fallback:
                    return await fallback(*args, **kwargs)
                raise FeatureNotEnabledError(f"Feature '{flag_name}' is not enabled")
            return await func(*args, **kwargs)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync functions, check local cache or assume disabled
            if flag_name not in feature_flag_manager._local_cache:
                if fallback:
                    return fallback(*args, **kwargs)
                raise FeatureNotEnabledError(f"Feature '{flag_name}' is not enabled")
            
            flag = feature_flag_manager._local_cache.get(flag_name)
            if not flag or not flag.enabled:
                if fallback:
                    return fallback(*args, **kwargs)
                raise FeatureNotEnabledError(f"Feature '{flag_name}' is not enabled")
            
            return func(*args, **kwargs)
        
        return async_wrapper if func.__code__.co_flags & 0x80 else sync_wrapper
    return decorator


class FeatureNotEnabledError(Exception):
    """Raised when a required feature is not enabled."""
    pass


# Convenience functions for common use cases
async def is_feature_enabled(flag_name: str, **kwargs) -> bool:
    """Quick check if feature is enabled."""
    return await feature_flag_manager.is_enabled(flag_name, **kwargs)


async def get_feature_variant(flag_name: str, user_id: str, **kwargs) -> str:
    """Quick get variant for A/B test."""
    return await feature_flag_manager.get_variant(flag_name, user_id, **kwargs)
