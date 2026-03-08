"""
Tests for Edge Cache Manager
"""
import pytest
from fastapi import Request, Response
from unittest.mock import MagicMock

from app.core.edge_cache import (
    EdgeCacheManager,
    EdgeCacheMiddleware,
    CacheTier,
    CacheConfig,
    get_cache_manager,
    invalidate_app_cache
)


class TestCacheConfig:
    """Test cache configuration"""
    
    def test_static_cache_config(self):
        """Test static asset cache config"""
        config = CacheConfig(
            tier=CacheTier.STATIC,
            max_age=31536000,
            stale_while_revalidate=0,
            vary_headers=["Accept-Encoding"]
        )
        
        cc_header = config.to_cache_control()
        
        assert "public" in cc_header
        assert "max-age=31536000" in cc_header
        assert "stale-while-revalidate" not in cc_header
    
    def test_medium_cache_config(self):
        """Test medium cache config"""
        config = CacheConfig(
            tier=CacheTier.MEDIUM,
            max_age=300,
            stale_while_revalidate=3600,
            vary_headers=["Accept", "Accept-Encoding"]
        )
        
        cc_header = config.to_cache_control()
        
        assert "public" in cc_header
        assert "max-age=300" in cc_header
        assert "stale-while-revalidate=3600" in cc_header
    
    def test_no_cache_config(self):
        """Test no-cache config"""
        config = CacheConfig(
            tier=CacheTier.NO_CACHE,
            max_age=0,
            stale_while_revalidate=0,
            vary_headers=[]
        )
        
        cc_header = config.to_cache_control()
        
        assert "no-store" in cc_header
        assert "no-cache" in cc_header


class TestEdgeCacheManager:
    """Test edge cache manager"""
    
    @pytest.fixture
    def cache_manager(self):
        return EdgeCacheManager()
    
    def test_get_cache_config_for_static(self, cache_manager):
        """Test cache config for static assets"""
        config = cache_manager.get_cache_config("/static/app.js")
        
        assert config.tier == CacheTier.STATIC
        assert config.max_age == 31536000
    
    def test_get_cache_config_for_categories(self, cache_manager):
        """Test cache config for categories endpoint"""
        config = cache_manager.get_cache_config("/api/v1/marketplace/categories")
        
        assert config.tier == CacheTier.LONG
        assert config.max_age == 3600
    
    def test_get_cache_config_for_apps(self, cache_manager):
        """Test cache config for apps listing"""
        config = cache_manager.get_cache_config("/api/v1/marketplace/apps")
        
        assert config.tier == CacheTier.MEDIUM
        assert config.max_age == 300
    
    def test_get_cache_config_for_app_detail(self, cache_manager):
        """Test cache config for app detail"""
        config = cache_manager.get_cache_config("/api/v1/marketplace/apps/my-app")
        
        assert config.tier == CacheTier.SHORT
        assert config.max_age == 60
    
    def test_get_cache_config_for_health(self, cache_manager):
        """Test cache config for health endpoint"""
        config = cache_manager.get_cache_config("/health")
        
        assert config.tier == CacheTier.NO_CACHE
    
    def test_apply_cache_headers(self, cache_manager):
        """Test applying cache headers"""
        response = Response(content='{"test": true}')
        
        result = cache_manager.apply_cache_headers(response, "/api/v1/marketplace/apps")
        
        assert "Cache-Control" in result.headers
        assert "Vary" in result.headers
        assert "Cache-Tag" in result.headers
    
    def test_generate_cache_tags_for_apps(self, cache_manager):
        """Test cache tag generation for apps"""
        tags = cache_manager._generate_cache_tags("/api/v1/marketplace/apps")
        
        assert "all" in tags
        assert "apps" in tags
    
    def test_generate_cache_tags_for_app_detail(self, cache_manager):
        """Test cache tag generation for app detail"""
        tags = cache_manager._generate_cache_tags("/api/v1/marketplace/apps/my-awesome-app")
        
        assert "all" in tags
        assert "apps" in tags
        assert "app:my-awesome-app" in tags
    
    def test_invalidate_by_tag(self, cache_manager):
        """Test invalidation by tag"""
        # Setup tracking
        cache_manager._track_cache_tags("/api/v1/apps/test", ["all", "apps", "app:test"])
        
        urls = cache_manager.invalidate_by_tag("app:test")
        
        assert "/api/v1/apps/test" in urls
        assert "app:test" not in cache_manager.tag_urls
    
    def test_invalidate_by_pattern(self, cache_manager):
        """Test invalidation by pattern"""
        cache_manager._track_cache_tags("/api/v1/apps/one", ["all", "apps"])
        cache_manager._track_cache_tags("/api/v1/apps/two", ["all", "apps"])
        cache_manager._track_cache_tags("/api/v1/categories", ["all", "categories"])
        
        urls = cache_manager.invalidate_by_pattern(r"/api/v1/apps/.*")
        
        assert len(urls) == 2
    
    def test_invalidate_app(self, cache_manager):
        """Test app-specific invalidation"""
        cache_manager._track_cache_tags("/api/v1/apps/my-app", ["all", "apps", "app:my-app"])
        
        urls = cache_manager.invalidate_app("my-app")
        
        assert "/api/v1/apps/my-app" in urls
    
    def test_invalidate_all_apps(self, cache_manager):
        """Test all apps invalidation"""
        cache_manager._track_cache_tags("/api/v1/apps/one", ["all", "apps"])
        cache_manager._track_cache_tags("/api/v1/apps/two", ["all", "apps"])
        
        urls = cache_manager.invalidate_all_apps()
        
        assert len(urls) == 2
    
    def test_generate_etag(self, cache_manager):
        """Test ETag generation"""
        content = {"id": 1, "name": "Test App"}
        
        etag = cache_manager.generate_etag(content)
        
        assert len(etag) == 16
        assert etag == cache_manager.generate_etag(content)  # Deterministic
    
    def test_check_etag_match(self, cache_manager):
        """Test ETag matching"""
        request = MagicMock()
        request.headers = {"If-None-Match": "abc123"}
        
        assert cache_manager.check_etag_match(request, "abc123") is True
        assert cache_manager.check_etag_match(request, "xyz789") is False
    
    def test_stats(self, cache_manager):
        """Test cache statistics"""
        stats = cache_manager.get_stats()
        
        assert "tracked_urls" in stats
        assert "tracked_tags" in stats
        assert "route_configs" in stats


class TestEdgeCacheMiddleware:
    """Test edge cache middleware"""
    
    @pytest.mark.asyncio
    async def test_middleware_applies_cache_headers(self):
        """Test middleware applies cache headers to GET requests"""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        
        app = FastAPI()
        app.add_middleware(EdgeCacheMiddleware)
        
        @app.get("/api/apps")
        def test_endpoint():
            return {"apps": []}
        
        client = TestClient(app)
        response = client.get("/api/apps")
        
        assert response.status_code == 200
        assert "Cache-Control" in response.headers
    
    @pytest.mark.asyncio
    async def test_middleware_skips_non_get(self):
        """Test middleware skips non-GET requests"""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        
        app = FastAPI()
        app.add_middleware(EdgeCacheMiddleware)
        
        @app.post("/api/apps")
        def test_endpoint():
            return {"created": True}
        
        client = TestClient(app)
        response = client.post("/api/apps")
        
        assert response.status_code == 200
        # Should not have cache headers for POST
        assert "Cache-Control" not in response.headers


class TestEdgeCacheIntegration:
    """Integration tests"""
    
    def test_get_cache_manager_singleton(self):
        """Test cache manager singleton"""
        manager1 = get_cache_manager()
        manager2 = get_cache_manager()
        
        assert manager1 is manager2
    
    def test_invalidate_app_cache_utility(self):
        """Test invalidate app cache utility function"""
        manager = get_cache_manager()
        manager._track_cache_tags("/api/v1/apps/test", ["all", "apps", "app:test"])
        
        urls = invalidate_app_cache("test")
        
        assert "/api/v1/apps/test" in urls
