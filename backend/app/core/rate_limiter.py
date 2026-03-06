"""
Advanced rate limiting with multiple storage backends.
Supports Redis, in-memory, and distributed rate limiting.
"""
import asyncio
import hashlib
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Dict, Optional, Tuple

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class RateLimitResult:
    """Result of a rate limit check."""
    allowed: bool
    remaining: int
    reset_time: int
    limit: int
    window: int
    retry_after: Optional[int] = None


class RateLimitStorage(ABC):
    """Abstract base class for rate limit storage backends."""
    
    @abstractmethod
    async def increment(self, key: str, window: int) -> int:
        """Increment counter and return current count."""
        pass
    
    @abstractmethod
    async def get(self, key: str) -> int:
        """Get current count without incrementing."""
        pass
    
    @abstractmethod
    async def reset(self, key: str) -> None:
        """Reset counter for key."""
        pass
    
    @abstractmethod
    async def ttl(self, key: str) -> int:
        """Get remaining TTL for key."""
        pass


class MemoryStorage(RateLimitStorage):
    """In-memory rate limit storage (not suitable for production)."""
    
    def __init__(self):
        self._storage: Dict[str, Tuple[int, float]] = {}  # key: (count, expiry)
        self._lock = asyncio.Lock()
    
    async def increment(self, key: str, window: int) -> int:
        async with self._lock:
            now = time.time()
            count, expiry = self._storage.get(key, (0, 0))
            
            if now > expiry:
                # Window expired, reset
                count = 1
                expiry = now + window
            else:
                count += 1
            
            self._storage[key] = (count, expiry)
            return count
    
    async def get(self, key: str) -> int:
        async with self._lock:
            now = time.time()
            count, expiry = self._storage.get(key, (0, 0))
            
            if now > expiry:
                return 0
            return count
    
    async def reset(self, key: str) -> None:
        async with self._lock:
            self._storage.pop(key, None)
    
    async def ttl(self, key: str) -> int:
        async with self._lock:
            now = time.time()
            _, expiry = self._storage.get(key, (0, 0))
            
            if now > expiry:
                return 0
            return int(expiry - now)
    
    async def cleanup(self) -> None:
        """Remove expired entries."""
        async with self._lock:
            now = time.time()
            expired = [k for k, (_, expiry) in self._storage.items() if now > expiry]
            for k in expired:
                del self._storage[k]


class RedisStorage(RateLimitStorage):
    """Redis-based rate limit storage for production."""
    
    def __init__(self, redis_url: str):
        self._redis_url = redis_url
        self._redis = None
        self._lock = asyncio.Lock()
    
    async def _get_redis(self):
        if self._redis is None:
            import redis.asyncio as aioredis
            self._redis = await aioredis.from_url(
                self._redis_url,
                encoding="utf-8",
                decode_responses=True,
            )
        return self._redis
    
    async def increment(self, key: str, window: int) -> int:
        try:
            redis = await self._get_redis()
            pipe = redis.pipeline()
            pipe.incr(key)
            pipe.expire(key, window)
            results = await pipe.execute()
            return results[0]
        except Exception as e:
            logger.error("Redis increment failed", error=str(e), key=key)
            # Fallback: allow request
            return 0
    
    async def get(self, key: str) -> int:
        try:
            redis = await self._get_redis()
            count = await redis.get(key)
            return int(count) if count else 0
        except Exception as e:
            logger.error("Redis get failed", error=str(e), key=key)
            return 0
    
    async def reset(self, key: str) -> None:
        try:
            redis = await self._get_redis()
            await redis.delete(key)
        except Exception as e:
            logger.error("Redis reset failed", error=str(e), key=key)
    
    async def ttl(self, key: str) -> int:
        try:
            redis = await self._get_redis()
            ttl = await redis.ttl(key)
            return max(0, int(ttl))
        except Exception as e:
            logger.error("Redis ttl failed", error=str(e), key=key)
            return 0


class RateLimiter:
    """Advanced rate limiter with sliding window algorithm."""
    
    def __init__(self, storage: Optional[RateLimitStorage] = None):
        self._storage = storage or MemoryStorage()
        self._default_limits: Dict[str, Tuple[int, int]] = {
            "default": (100, 60),      # 100 requests per minute
            "admin": (30, 60),         # 30 requests per minute
            "upload": (10, 60),        # 10 uploads per minute
            "auth": (5, 60),           # 5 auth attempts per minute
            "strict": (10, 60),        # 10 requests per minute
        }
    
    def _parse_limit(self, limit_str: str) -> Tuple[int, int]:
        """Parse limit string like '100/minute' to (count, window_seconds)."""
        parts = limit_str.split("/")
        if len(parts) != 2:
            raise ValueError(f"Invalid limit format: {limit_str}")
        
        count = int(parts[0])
        unit = parts[1].lower()
        
        unit_seconds = {
            "second": 1,
            "seconds": 1,
            "minute": 60,
            "minutes": 60,
            "hour": 3600,
            "hours": 3600,
            "day": 86400,
            "days": 86400,
        }
        
        window = unit_seconds.get(unit, 60)
        return count, window
    
    def _make_key(self, identifier: str, limit_name: str) -> str:
        """Create rate limit key."""
        return f"ratelimit:{limit_name}:{identifier}"
    
    async def check(
        self,
        identifier: str,
        limit: str = "default",
        key_prefix: Optional[str] = None,
    ) -> RateLimitResult:
        """
        Check if request is within rate limit.
        
        Args:
            identifier: Unique identifier (IP, user ID, etc.)
            limit: Limit name or string like "100/minute"
            key_prefix: Optional prefix for the key
            
        Returns:
            RateLimitResult with allowance status and metadata
        """
        # Parse limit
        if limit in self._default_limits:
            limit_count, window = self._default_limits[limit]
        else:
            try:
                limit_count, window = self._parse_limit(limit)
            except ValueError:
                limit_count, window = self._default_limits["default"]
        
        # Create key
        key = self._make_key(identifier, limit)
        if key_prefix:
            key = f"{key_prefix}:{key}"
        
        # Increment counter
        current_count = await self._storage.increment(key, window)
        
        # Get remaining TTL
        ttl = await self._storage.ttl(key)
        reset_time = int(time.time()) + ttl
        
        # Check if allowed
        allowed = current_count <= limit_count
        remaining = max(0, limit_count - current_count)
        
        retry_after = None
        if not allowed:
            retry_after = ttl
        
        return RateLimitResult(
            allowed=allowed,
            remaining=remaining,
            reset_time=reset_time,
            limit=limit_count,
            window=window,
            retry_after=retry_after,
        )
    
    async def is_allowed(
        self,
        identifier: str,
        limit: str = "default",
    ) -> bool:
        """Simple check if request is allowed."""
        result = await self.check(identifier, limit)
        return result.allowed
    
    async def reset(self, identifier: str, limit: str = "default") -> None:
        """Reset rate limit for identifier."""
        key = self._make_key(identifier, limit)
        await self._storage.reset(key)


# Global rate limiter instance
_rate_limiter: Optional[RateLimiter] = None


def get_rate_limiter() -> RateLimiter:
    """Get or create global rate limiter instance."""
    global _rate_limiter
    
    if _rate_limiter is None:
        # Choose storage backend
        if settings.REDIS_URL:
            try:
                storage = RedisStorage(settings.REDIS_URL)
                logger.info("Using Redis for rate limiting")
            except ImportError:
                logger.warning("Redis not available, using memory storage")
                storage = MemoryStorage()
        else:
            storage = MemoryStorage()
            logger.info("Using memory storage for rate limiting")
        
        _rate_limiter = RateLimiter(storage)
    
    return _rate_limiter


# Decorator for rate limiting
def rate_limit(limit: str = "default", key_func=None):
    """
    Decorator to apply rate limiting to a function.
    
    Args:
        limit: Limit name or string like "100/minute"
        key_func: Function to extract identifier from args/kwargs
    """
    def decorator(func):
        async def wrapper(*args, **kwargs):
            limiter = get_rate_limiter()
            
            # Get identifier
            if key_func:
                identifier = key_func(*args, **kwargs)
            else:
                # Default: use first arg or "default"
                identifier = args[0] if args else "default"
            
            # Check rate limit
            result = await limiter.check(identifier, limit)
            
            if not result.allowed:
                from app.core.api_responses import RateLimitException
                raise RateLimitException(
                    message=f"Rate limit exceeded. Try again in {result.retry_after} seconds.",
                    retry_after=result.retry_after,
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator
