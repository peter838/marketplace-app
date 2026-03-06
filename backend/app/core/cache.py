"""Caching layer with Redis/memory fallback."""
import json
import pickle
from abc import ABC, abstractmethod
from typing import Any, Optional
from functools import wraps
import asyncio

from cachetools import TTLCache

from app.core.config import settings


class CacheBackend(ABC):
    """Abstract cache backend."""
    
    @abstractmethod
    async def get(self, key: str) -> Optional[Any]:
        pass
    
    @abstractmethod
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        pass
    
    @abstractmethod
    async def delete(self, key: str) -> None:
        pass
    
    @abstractmethod
    async def flush(self) -> None:
        pass
    
    @abstractmethod
    async def health_check(self) -> bool:
        pass


class MemoryCacheBackend(CacheBackend):
    """In-memory cache using cachetools."""
    
    def __init__(self, maxsize: int = 1000, default_ttl: int = 300):
        self._cache: TTLCache = TTLCache(maxsize=maxsize, ttl=default_ttl)
        self._default_ttl = default_ttl
        self._lock = asyncio.Lock()
    
    async def get(self, key: str) -> Optional[Any]:
        async with self._lock:
            try:
                return self._cache[key]
            except KeyError:
                return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        async with self._lock:
            # cachetools doesn't support per-item TTL, so we use default
            self._cache[key] = value
    
    async def delete(self, key: str) -> None:
        async with self._lock:
            self._cache.pop(key, None)
    
    async def flush(self) -> None:
        async with self._lock:
            self._cache.clear()
    
    async def health_check(self) -> bool:
        return True


class RedisCacheBackend(CacheBackend):
    """Redis cache backend."""
    
    def __init__(self, redis_url: str, default_ttl: int = 300, ssl: bool = False):
        self._redis_url = redis_url
        self._default_ttl = default_ttl
        self._ssl = ssl
        self._client = None
    
    def _get_client(self):
        if self._client is None:
            import redis.asyncio as aioredis
            self._client = aioredis.from_url(
                self._redis_url,
                ssl=self._ssl,
                decode_responses=False,
                socket_connect_timeout=5,
                socket_timeout=5,
                health_check_interval=30,
            )
        return self._client
    
    def _serialize(self, value: Any) -> bytes:
        """Serialize value to bytes."""
        try:
            return pickle.dumps(value)
        except (pickle.PickleError, TypeError):
            return json.dumps(value, default=str).encode()
    
    def _deserialize(self, data: bytes) -> Any:
        """Deserialize bytes to value."""
        try:
            return pickle.loads(data)
        except (pickle.PickleError, TypeError):
            return json.loads(data.decode())
    
    async def get(self, key: str) -> Optional[Any]:
        try:
            client = self._get_client()
            data = await client.get(key)
            if data is None:
                return None
            return self._deserialize(data)
        except Exception:
            return None
    
    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        try:
            client = self._get_client()
            serialized = self._serialize(value)
            await client.setex(key, ttl or self._default_ttl, serialized)
        except Exception:
            pass
    
    async def delete(self, key: str) -> None:
        try:
            client = self._get_client()
            await client.delete(key)
        except Exception:
            pass
    
    async def flush(self) -> None:
        try:
            client = self._get_client()
            await client.flushdb()
        except Exception:
            pass
    
    async def health_check(self) -> bool:
        try:
            client = self._get_client()
            await client.ping()
            return True
        except Exception:
            return False


# Global cache instance
_cache_instance: Optional[CacheBackend] = None


def get_cache() -> CacheBackend:
    """Get or create cache backend."""
    global _cache_instance
    if _cache_instance is None:
        if settings.redis_enabled:
            _cache_instance = RedisCacheBackend(
                settings.REDIS_URL,
                default_ttl=settings.CACHE_TTL_DEFAULT,
                ssl=settings.REDIS_SSL
            )
        else:
            _cache_instance = MemoryCacheBackend(
                maxsize=1000,
                default_ttl=settings.CACHE_TTL_DEFAULT
            )
    return _cache_instance


# Cache key generators
def cache_key_apps(page: int, per_page: int, category: Optional[str], search: Optional[str], sort_by: str) -> str:
    """Generate cache key for apps list."""
    category = category or "all"
    search = search or "none"
    return f"apps:list:{page}:{per_page}:{category}:{search}:{sort_by}"


def cache_key_app(slug: str) -> str:
    """Generate cache key for single app."""
    return f"apps:detail:{slug}"


def cache_key_categories() -> str:
    """Generate cache key for categories."""
    return "categories:all"


def cache_key_analytics(app_id: Optional[str] = None) -> str:
    """Generate cache key for analytics."""
    if app_id:
        return f"analytics:app:{app_id}"
    return "analytics:global"


# Cache decorators
def cached(key_func, ttl: Optional[int] = None):
    """Decorator to cache function results."""
    def decorator(func):
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            cache = get_cache()
            cache_key = key_func(*args, **kwargs)
            
            # Try to get from cache
            cached_value = await cache.get(cache_key)
            if cached_value is not None:
                return cached_value
            
            # Call function
            result = await func(*args, **kwargs)
            
            # Store in cache
            await cache.set(cache_key, result, ttl)
            
            return result
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we can't use async cache
            # This is a simplified version for compatibility
            return func(*args, **kwargs)
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    return decorator


def invalidate_cache_pattern(pattern: str):
    """Invalidate cache keys matching pattern."""
    # Note: This is a simplified implementation
    # For production, use Redis SCAN or similar
    pass
