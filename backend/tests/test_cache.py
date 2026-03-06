"""Tests for caching layer."""
import pytest
import asyncio
from unittest.mock import Mock, patch, AsyncMock

from app.core.cache import (
    MemoryCacheBackend,
    RedisCacheBackend,
    cache_key_apps,
    cache_key_app,
    cache_key_categories,
    cache_key_analytics,
    get_cache,
)


class TestMemoryCacheBackend:
    """Tests for memory cache backend."""
    
    @pytest.fixture
    def cache(self):
        return MemoryCacheBackend(maxsize=100, default_ttl=300)
    
    @pytest.mark.asyncio
    async def test_set_and_get(self, cache):
        """Should store and retrieve values."""
        await cache.set("key1", "value1")
        result = await cache.get("key1")
        
        assert result == "value1"
    
    @pytest.mark.asyncio
    async def test_get_missing_key(self, cache):
        """Should return None for missing keys."""
        result = await cache.get("nonexistent")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_delete(self, cache):
        """Should delete keys."""
        await cache.set("key1", "value1")
        await cache.delete("key1")
        result = await cache.get("key1")
        
        assert result is None
    
    @pytest.mark.asyncio
    async def test_flush(self, cache):
        """Should clear all keys."""
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        await cache.flush()
        
        assert await cache.get("key1") is None
        assert await cache.get("key2") is None
    
    @pytest.mark.asyncio
    async def test_health_check(self, cache):
        """Should always be healthy."""
        result = await cache.health_check()
        
        assert result is True


class TestCacheKeyGenerators:
    """Tests for cache key generators."""
    
    def test_cache_key_apps(self):
        """Should generate correct apps list key."""
        key = cache_key_apps(1, 12, "procurement", "search", "newest")
        
        assert "apps:list" in key
        assert "1:12" in key
        assert "procurement" in key
        assert "search" in key
    
    def test_cache_key_app(self):
        """Should generate correct app detail key."""
        key = cache_key_app("my-app")
        
        assert key == "apps:detail:my-app"
    
    def test_cache_key_categories(self):
        """Should generate correct categories key."""
        key = cache_key_categories()
        
        assert key == "categories:all"
    
    def test_cache_key_analytics_global(self):
        """Should generate correct global analytics key."""
        key = cache_key_analytics()
        
        assert key == "analytics:global"
    
    def test_cache_key_analytics_app(self):
        """Should generate correct app analytics key."""
        key = cache_key_analytics("app-123")
        
        assert key == "analytics:app:app-123"


class TestGetCache:
    """Tests for get_cache function."""
    
    def test_returns_memory_cache_by_default(self):
        """Should return memory cache when Redis not configured."""
        with patch("app.core.cache.settings") as mock_settings:
            mock_settings.redis_enabled = False
            mock_settings.CACHE_TTL_DEFAULT = 300
            
            # Reset global cache instance
            import app.core.cache as cache_module
            cache_module._cache_instance = None
            
            cache = get_cache()
            
            assert isinstance(cache, MemoryCacheBackend)
