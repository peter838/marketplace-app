"""
Database Query Result Caching

Provides caching for database query results with automatic invalidation.
Uses Redis for distributed caching.
"""
import hashlib
import json
import pickle
from typing import Any, Optional, List, Callable, Dict
from functools import wraps
from datetime import timedelta

from app.core.cache import get_cache
from app.core.logging import get_logger

logger = get_logger(__name__)


class QueryCache:
    """
    Cache for database query results.
    
    Features:
    - Automatic cache key generation from query parameters
    - Tag-based invalidation for related queries
    - Configurable TTL per query type
    - Cache warming support
    """
    
    DEFAULT_TTL = 300  # 5 minutes
    
    def __init__(self, prefix: str = "query", default_ttl: int = DEFAULT_TTL):
        self.prefix = prefix
        self.default_ttl = default_ttl
        self._cache = None
    
    def _get_cache(self):
        """Get cache instance."""
        if self._cache is None:
            self._cache = get_cache()
        return self._cache
    
    def _generate_key(self, query_name: str, params: Optional[Dict] = None) -> str:
        """Generate cache key from query name and parameters."""
        if params:
            # Sort params for consistent key generation
            param_str = json.dumps(params, sort_keys=True, default=str)
            param_hash = hashlib.sha256(param_str.encode()).hexdigest()[:16]
            return f"{self.prefix}:{query_name}:{param_hash}"
        return f"{self.prefix}:{query_name}"
    
    async def get(self, query_name: str, params: Optional[Dict] = None) -> Optional[Any]:
        """Get cached query result."""
        key = self._generate_key(query_name, params)
        cache = self._get_cache()
        
        try:
            result = await cache.get(key)
            if result is not None:
                logger.debug("Query cache hit", query=query_name)
                return pickle.loads(result) if isinstance(result, bytes) else result
        except Exception as e:
            logger.warning("Query cache get failed", error=str(e), query=query_name)
        
        return None
    
    async def set(
        self,
        query_name: str,
        result: Any,
        params: Optional[Dict] = None,
        ttl: Optional[int] = None,
        tags: Optional[List[str]] = None,
    ) -> None:
        """Cache query result."""
        key = self._generate_key(query_name, params)
        cache = self._get_cache()
        
        try:
            # Serialize result
            serialized = pickle.dumps(result)
            await cache.set(key, serialized, ttl=ttl or self.default_ttl)
            
            # Store tags for invalidation
            if tags:
                for tag in tags:
                    tag_key = f"{self.prefix}:tags:{tag}"
                    tagged_queries = await cache.get(tag_key) or []
                    if key not in tagged_queries:
                        tagged_queries.append(key)
                        await cache.set(tag_key, tagged_queries, ttl=ttl or self.default_ttl)
            
            logger.debug("Query cached", query=query_name, ttl=ttl or self.default_ttl)
        except Exception as e:
            logger.warning("Query cache set failed", error=str(e), query=query_name)
    
    async def invalidate(self, query_name: str, params: Optional[Dict] = None) -> None:
        """Invalidate cached query result."""
        key = self._generate_key(query_name, params)
        cache = self._get_cache()
        
        try:
            await cache.delete(key)
            logger.debug("Query cache invalidated", query=query_name)
        except Exception as e:
            logger.warning("Query cache invalidation failed", error=str(e), query=query_name)
    
    async def invalidate_by_tag(self, tag: str) -> None:
        """Invalidate all queries with a given tag."""
        cache = self._get_cache()
        tag_key = f"{self.prefix}:tags:{tag}"
        
        try:
            tagged_queries = await cache.get(tag_key) or []
            for key in tagged_queries:
                await cache.delete(key)
            await cache.delete(tag_key)
            
            logger.debug("Query cache invalidated by tag", tag=tag, count=len(tagged_queries))
        except Exception as e:
            logger.warning("Query cache tag invalidation failed", error=str(e), tag=tag)
    
    async def invalidate_pattern(self, pattern: str) -> None:
        """Invalidate queries matching pattern."""
        # Note: This requires Redis scan support
        cache = self._get_cache()
        
        try:
            # Try to use Redis pattern delete if available
            if hasattr(cache, 'delete_pattern'):
                count = await cache.delete_pattern(f"{self.prefix}:{pattern}")
                logger.debug("Query cache invalidated by pattern", pattern=pattern, count=count)
        except Exception as e:
            logger.warning("Query cache pattern invalidation failed", error=str(e), pattern=pattern)


def cached_query(
    query_name: str,
    ttl: Optional[int] = None,
    tags: Optional[List[str]] = None,
    key_func: Optional[Callable] = None,
):
    """
    Decorator to cache function results.
    
    Args:
        query_name: Name of the query for cache key
        ttl: Cache TTL in seconds
        tags: Tags for group invalidation
        key_func: Function to generate cache key from arguments
    """
    def decorator(func):
        cache = QueryCache()
        
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            # Generate params for cache key
            if key_func:
                params = key_func(*args, **kwargs)
            else:
                params = {"args": args, "kwargs": kwargs}
            
            # Try to get from cache
            cached = await cache.get(query_name, params)
            if cached is not None:
                return cached
            
            # Execute function
            result = await func(*args, **kwargs)
            
            # Cache result
            await cache.set(query_name, result, params, ttl=ttl, tags=tags)
            
            return result
        
        # Add cache management methods to wrapper
        async def invalidate_cache(*args, **kwargs):
            if key_func:
                params = key_func(*args, **kwargs)
            else:
                params = {"args": args, "kwargs": kwargs}
            await cache.invalidate(query_name, params)
        
        async def refresh_cache(*args, **kwargs):
            await invalidate_cache(*args, **kwargs)
            return await async_wrapper(*args, **kwargs)
        
        async def invalidate_by_tag(tag: str):
            await cache.invalidate_by_tag(tag)
        
        async def get_cache_info():
            return {
                "query_name": query_name,
                "ttl": ttl or cache.default_ttl,
                "tags": tags,
            }
        
        async_wrapper.invalidate = invalidate_cache
        async_wrapper.refresh = refresh_cache
        async_wrapper.invalidate_by_tag = invalidate_by_tag
        async_wrapper.cache_info = get_cache_info
        
        return async_wrapper
    return decorator


class CacheWarmer:
    """
    Warms cache by pre-executing common queries.
    """
    
    def __init__(self):
        self._warmup_tasks: List[Callable] = []
    
    def register(self, func: Callable, *args, **kwargs):
        """Register a function to be called during warmup."""
        self._warmup_tasks.append((func, args, kwargs))
    
    async def warm(self) -> Dict[str, Any]:
        """Execute all warmup tasks."""
        results = {"success": 0, "failed": 0, "errors": []}
        
        for func, args, kwargs in self._warmup_tasks:
            try:
                await func(*args, **kwargs)
                results["success"] += 1
            except Exception as e:
                results["failed"] += 1
                results["errors"].append(str(e))
                logger.warning("Cache warmup task failed", error=str(e))
        
        return results


# Global cache warmer instance
cache_warmer = CacheWarmer()
