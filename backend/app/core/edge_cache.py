"""
Edge Caching Manager
Intelligent edge caching with stale-while-revalidate pattern
"""
import json
import hashlib
from typing import Optional, Dict, Any, Callable, List
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum
import asyncio

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class CacheTier(Enum):
    """Cache tier levels"""
    STATIC = "static"  # 1 year - immutable assets
    LONG = "long"      # 1 hour - rarely changing
    MEDIUM = "medium"  # 5 minutes - semi-dynamic
    SHORT = "short"    # 1 minute - frequently changing
    NO_CACHE = "no_cache"


@dataclass
class CacheConfig:
    """Cache configuration for a route"""
    tier: CacheTier
    max_age: int  # seconds
    stale_while_revalidate: int  # seconds
    vary_headers: List[str]
    private: bool = False
    
    def to_cache_control(self) -> str:
        """Generate Cache-Control header value"""
        directives = []
        
        if self.tier == CacheTier.NO_CACHE:
            return "no-store, no-cache, must-revalidate"
        
        if self.private:
            directives.append("private")
        else:
            directives.append("public")
        
        directives.append(f"max-age={self.max_age}")
        
        if self.stale_while_revalidate > 0:
            directives.append(f"stale-while-revalidate={self.stale_while_revalidate}")
        
        return ", ".join(directives)


# Default cache configurations
CACHE_CONFIGS = {
    # Static assets
    CacheTier.STATIC: CacheConfig(
        tier=CacheTier.STATIC,
        max_age=31536000,  # 1 year
        stale_while_revalidate=0,
        vary_headers=["Accept-Encoding"]
    ),
    # API responses - categories (rarely change)
    CacheTier.LONG: CacheConfig(
        tier=CacheTier.LONG,
        max_age=3600,  # 1 hour
        stale_while_revalidate=86400,  # 24 hours
        vary_headers=["Accept", "Accept-Encoding", "Accept-Language"]
    ),
    # API responses - app listings
    CacheTier.MEDIUM: CacheConfig(
        tier=CacheTier.MEDIUM,
        max_age=300,  # 5 minutes
        stale_while_revalidate=3600,  # 1 hour
        vary_headers=["Accept", "Accept-Encoding", "Accept-Language"]
    ),
    # API responses - app details, search
    CacheTier.SHORT: CacheConfig(
        tier=CacheTier.SHORT,
        max_age=60,  # 1 minute
        stale_while_revalidate=300,  # 5 minutes
        vary_headers=["Accept", "Accept-Encoding", "Accept-Language"]
    ),
    # No cache - for dynamic/auth endpoints
    CacheTier.NO_CACHE: CacheConfig(
        tier=CacheTier.NO_CACHE,
        max_age=0,
        stale_while_revalidate=0,
        private=True,
        vary_headers=["Authorization", "Accept", "Accept-Encoding"]
    ),
}


class EdgeCacheManager:
    """
    Intelligent edge caching manager
    
    Features:
    - Route-based cache configuration
    - Stale-while-revalidate pattern
    - Cache warming on deploy
    - Smart cache invalidation
    - Regional cache variations
    """
    
    def __init__(self):
        self.route_configs: Dict[str, CacheConfig] = {}
        self.cache_tags: Dict[str, List[str]] = {}  # url -> tags mapping
        self.tag_urls: Dict[str, List[str]] = {}    # tag -> urls mapping
        self.warm_queue: asyncio.Queue = asyncio.Queue()
        self._setup_default_configs()
        
    def _setup_default_configs(self):
        """Setup default cache configurations for routes"""
        # Static assets
        self.route_configs[r"^/static/"] = CACHE_CONFIGS[CacheTier.STATIC]
        self.route_configs[r"^/assets/"] = CACHE_CONFIGS[CacheTier.STATIC]
        
        # API endpoints
        self.route_configs[r"^/api/v\d+/marketplace/categories"] = CACHE_CONFIGS[CacheTier.LONG]
        self.route_configs[r"^/api/v\d+/marketplace/apps$"] = CACHE_CONFIGS[CacheTier.MEDIUM]
        self.route_configs[r"^/api/v\d+/marketplace/apps/[^/]+$"] = CACHE_CONFIGS[CacheTier.SHORT]
        self.route_configs[r"^/api/v\d+/marketplace/apps/[^/]+/stats"] = CACHE_CONFIGS[CacheTier.SHORT]
        
        # Health checks - no cache
        self.route_configs[r"^/health"] = CacheConfig(
            tier=CacheTier.NO_CACHE,
            max_age=0,
            stale_while_revalidate=0,
            vary_headers=[]
        )
        
    def get_cache_config(self, path: str) -> CacheConfig:
        """Get cache config for a path"""
        import re
        
        for pattern, config in self.route_configs.items():
            if re.match(pattern, path):
                return config
        
        # Default: no cache
        return CACHE_CONFIGS[CacheTier.NO_CACHE]
    
    def apply_cache_headers(
        self, 
        response: Response, 
        path: str,
        custom_tags: Optional[List[str]] = None
    ) -> Response:
        """Apply appropriate cache headers to response"""
        config = self.get_cache_config(path)
        
        if config.tier == CacheTier.NO_CACHE:
            response.headers["Cache-Control"] = config.to_cache_control()
            return response
        
        # Set Cache-Control
        response.headers["Cache-Control"] = config.to_cache_control()
        
        # Set Vary header
        if config.vary_headers:
            response.headers["Vary"] = ", ".join(config.vary_headers)
        
        # Set cache tags for invalidation
        tags = custom_tags or self._generate_cache_tags(path)
        if tags:
            response.headers["Cache-Tag"] = ", ".join(tags)
            self._track_cache_tags(path, tags)
        
        return response
    
    def _generate_cache_tags(self, path: str) -> List[str]:
        """Generate cache tags for a path"""
        tags = ["all"]
        
        if "/marketplace/apps" in path:
            tags.append("apps")
            # Extract app slug if present
            parts = path.split("/")
            if len(parts) > 4 and parts[-1]:
                tags.append(f"app:{parts[-1]}")
        
        if "/categories" in path:
            tags.append("categories")
        
        if "/admin" in path:
            tags.append("admin")
        
        return tags
    
    def _track_cache_tags(self, url: str, tags: List[str]):
        """Track cache tags for invalidation"""
        self.cache_tags[url] = tags
        
        for tag in tags:
            if tag not in self.tag_urls:
                self.tag_urls[tag] = []
            if url not in self.tag_urls[tag]:
                self.tag_urls[tag].append(url)
    
    def invalidate_by_tag(self, tag: str) -> List[str]:
        """Invalidate all URLs with a given tag"""
        urls = self.tag_urls.get(tag, [])
        
        # Clear from tracking
        for url in urls:
            if url in self.cache_tags:
                del self.cache_tags[url]
        
        if tag in self.tag_urls:
            del self.tag_urls[tag]
        
        logger.info(f"Invalidated {len(urls)} URLs for tag: {tag}")
        return urls
    
    def invalidate_by_pattern(self, pattern: str) -> List[str]:
        """Invalidate URLs matching a pattern"""
        import re
        
        matching_urls = [
            url for url in self.cache_tags.keys()
            if re.search(pattern, url)
        ]
        
        for url in matching_urls:
            tags = self.cache_tags.pop(url, [])
            for tag in tags:
                if tag in self.tag_urls:
                    self.tag_urls[tag] = [u for u in self.tag_urls[tag] if u != url]
        
        logger.info(f"Invalidated {len(matching_urls)} URLs matching pattern: {pattern}")
        return matching_urls
    
    def invalidate_app(self, app_slug: str) -> List[str]:
        """Invalidate cache for a specific app"""
        return self.invalidate_by_tag(f"app:{app_slug}")
    
    def invalidate_all_apps(self) -> List[str]:
        """Invalidate all app-related cache"""
        return self.invalidate_by_tag("apps")
    
    def invalidate_categories(self) -> List[str]:
        """Invalidate category cache"""
        return self.invalidate_by_tag("categories")
    
    async def warm_cache(self, urls: List[str]):
        """Add URLs to cache warming queue"""
        for url in urls:
            await self.warm_queue.put(url)
        
        logger.info(f"Added {len(urls)} URLs to cache warming queue")
    
    async def process_warm_queue(self, base_url: str):
        """Process cache warming queue"""
        import aiohttp
        
        async with aiohttp.ClientSession() as session:
            while not self.warm_queue.empty():
                try:
                    url = await asyncio.wait_for(self.warm_queue.get(), timeout=1.0)
                    full_url = f"{base_url}{url}"
                    
                    async with session.get(full_url) as response:
                        if response.status == 200:
                            logger.debug(f"Warmed cache for: {url}")
                        else:
                            logger.warning(f"Failed to warm cache for {url}: {response.status}")
                
                except asyncio.TimeoutError:
                    break
                except Exception as e:
                    logger.error(f"Error warming cache: {e}")
    
    def generate_etag(self, content: Any) -> str:
        """Generate ETag for content"""
        content_str = json.dumps(content, sort_keys=True, default=str)
        return hashlib.md5(content_str.encode()).hexdigest()[:16]
    
    def check_etag_match(self, request: Request, etag: str) -> bool:
        """Check if client has matching ETag"""
        if_none_match = request.headers.get("If-None-Match")
        return if_none_match == etag if if_none_match else False
    
    def get_stats(self) -> Dict[str, Any]:
        """Get cache statistics"""
        return {
            "tracked_urls": len(self.cache_tags),
            "tracked_tags": len(self.tag_urls),
            "warm_queue_size": self.warm_queue.qsize(),
            "route_configs": len(self.route_configs),
            "tag_distribution": {
                tag: len(urls) for tag, urls in self.tag_urls.items()
            }
        }


class EdgeCacheMiddleware(BaseHTTPMiddleware):
    """Middleware for edge cache management"""
    
    def __init__(self, app, cache_manager: Optional[EdgeCacheManager] = None):
        super().__init__(app)
        self.cache = cache_manager or EdgeCacheManager()
    
    async def dispatch(self, request: Request, call_next):
        """Apply edge caching"""
        # Skip non-GET requests
        if request.method != "GET":
            return await call_next(request)
        
        response = await call_next(request)
        
        # Apply cache headers
        self.cache.apply_cache_headers(response, str(request.url.path))
        
        return response


# Global cache manager instance
_cache_manager: Optional[EdgeCacheManager] = None


def get_cache_manager() -> EdgeCacheManager:
    """Get or create global cache manager"""
    global _cache_manager
    if _cache_manager is None:
        _cache_manager = EdgeCacheManager()
    return _cache_manager


def invalidate_app_cache(app_slug: str) -> List[str]:
    """Utility function to invalidate app cache"""
    return get_cache_manager().invalidate_app(app_slug)


def invalidate_all_apps_cache() -> List[str]:
    """Utility function to invalidate all apps cache"""
    return get_cache_manager().invalidate_all_apps()
