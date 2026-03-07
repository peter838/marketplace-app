"""
Edge Caching Utilities for Vercel/CDN
Optimizes cache headers and cache invalidation strategies
"""

import hashlib
import time
from typing import Optional, Dict, Any, List
from datetime import datetime, timedelta
from functools import wraps
import asyncio

from fastapi import Request, Response


class EdgeCacheConfig:
    """Configuration for edge caching strategies"""
    
    # Cache durations in seconds
    STATIC_ASSETS = 31536000  # 1 year (immutable)
    API_LIST = 300  # 5 minutes
    API_DETAIL = 600  # 10 minutes
    API_SEARCH = 60  # 1 minute
    USER_SPECIFIC = 0  # No cache
    
    # Stale-while-revalidate windows
    SWR_STATIC = 86400  # 1 day
    SWR_API = 60  # 1 minute


class EdgeCacheManager:
    """Manages edge caching headers and invalidation"""
    
    def __init__(self):
        self._invalidation_queue: List[str] = []
        self._last_purge = time.time()
    
    def generate_etag(self, data: Any) -> str:
        """Generate ETag from data"""
        content = str(data).encode('utf-8')
        return f'"{hashlib.md5(content).hexdigest()[:16]}"'
    
    def set_cache_headers(
        self,
        response: Response,
        max_age: int,
        stale_while_revalidate: Optional[int] = None,
        etag: Optional[str] = None,
        vary: Optional[List[str]] = None,
        private: bool = False,
        immutable: bool = False
    ) -> None:
        """Set comprehensive cache control headers"""
        
        directives = []
        
        if private:
            directives.append('private')
        else:
            directives.append('public')
        
        directives.append(f'max-age={max_age}')
        
        if stale_while_revalidate:
            directives.append(f'stale-while-revalidate={stale_while_revalidate}')
        
        if immutable:
            directives.append('immutable')
        
        response.headers['Cache-Control'] = ', '.join(directives)
        
        if etag:
            response.headers['ETag'] = etag
        
        if vary:
            response.headers['Vary'] = ', '.join(vary)
        
        # Add CDN-specific headers
        response.headers['CDN-Cache-Control'] = response.headers['Cache-Control']
        response.headers['Vercel-CDN-Cache-Control'] = response.headers['Cache-Control']
    
    def set_static_asset_headers(self, response: Response, etag: str) -> None:
        """Set headers for static assets (immutable)"""
        self.set_cache_headers(
            response=response,
            max_age=EdgeCacheConfig.STATIC_ASSETS,
            etag=etag,
            immutable=True
        )
    
    def set_api_list_headers(self, response: Response, etag: str) -> None:
        """Set headers for API list endpoints"""
        self.set_cache_headers(
            response=response,
            max_age=EdgeCacheConfig.API_LIST,
            stale_while_revalidate=EdgeCacheConfig.SWR_API,
            etag=etag,
            vary=['Accept-Encoding', 'Accept-Language']
        )
    
    def set_api_detail_headers(self, response: Response, etag: str) -> None:
        """Set headers for API detail endpoints"""
        self.set_cache_headers(
            response=response,
            max_age=EdgeCacheConfig.API_DETAIL,
            stale_while_revalidate=EdgeCacheConfig.SWR_API,
            etag=etag
        )
    
    def set_no_cache_headers(self, response: Response) -> None:
        """Set headers to disable caching"""
        response.headers['Cache-Control'] = 'no-store, no-cache, must-revalidate, proxy-revalidate'
        response.headers['Pragma'] = 'no-cache'
        response.headers['Expires'] = '0'
    
    def check_conditional_request(
        self,
        request: Request,
        current_etag: str,
        last_modified: Optional[datetime] = None
    ) -> bool:
        """Check if request is conditional (If-None-Match, If-Modified-Since)
        
        Returns True if content hasn't changed (return 304)
        """
        # Check If-None-Match (ETag)
        if_none_match = request.headers.get('if-none-match')
        if if_none_match and if_none_match == current_etag:
            return True
        
        # Check If-Modified-Since
        if last_modified:
            if_modified_since = request.headers.get('if-modified-since')
            if if_modified_since:
                try:
                    from email.utils import parsedate_to_datetime
                    client_date = parsedate_to_datetime(if_modified_since)
                    if last_modified <= client_date:
                        return True
                except (ValueError, TypeError):
                    pass
        
        return False
    
    async def invalidate_pattern(self, pattern: str) -> None:
        """Queue a cache invalidation pattern"""
        self._invalidation_queue.append(pattern)
        
        # Batch invalidations every 5 seconds
        if time.time() - self._last_purge > 5:
            await self._process_invalidations()
    
    async def _process_invalidations(self) -> None:
        """Process queued invalidations"""
        if not self._invalidation_queue:
            return
        
        patterns = self._invalidation_queue.copy()
        self._invalidation_queue.clear()
        self._last_purge = time.time()
        
        # In production, this would call Vercel's API or CDN purge endpoint
        # For now, we just log the patterns
        print(f"[EdgeCache] Would invalidate patterns: {patterns}")
    
    async def purge_all(self) -> None:
        """Purge all cached content"""
        await self.invalidate_pattern('/*')


# Global instance
edge_cache_manager = EdgeCacheManager()


def cached_response(
    max_age: int = 300,
    stale_while_revalidate: Optional[int] = None,
    key_func: Optional[callable] = None
):
    """Decorator for caching endpoint responses"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract request and response from args
            request = None
            response = None
            for arg in args:
                if isinstance(arg, Request):
                    request = arg
                elif isinstance(arg, Response):
                    response = arg
            
            result = await func(*args, **kwargs)
            
            if response and isinstance(result, dict):
                # Generate cache key
                if key_func and request:
                    cache_key = key_func(request)
                else:
                    cache_key = str(result)
                
                etag = edge_cache_manager.generate_etag(cache_key)
                
                # Check conditional request
                if request and edge_cache_manager.check_conditional_request(request, etag):
                    response.status_code = 304
                    return Response(status_code=304)
                
                # Set cache headers
                edge_cache_manager.set_cache_headers(
                    response=response,
                    max_age=max_age,
                    stale_while_revalidate=stale_while_revalidate,
                    etag=etag
                )
            
            return result
        return wrapper
    return decorator


class CacheTags:
    """Cache tag constants for granular invalidation"""
    APPS = 'apps'
    CATEGORIES = 'categories'
    FEATURED = 'featured'
    SEARCH = 'search'
    APP_DETAIL = 'app:{slug}'
    
    @classmethod
    def app_detail(cls, slug: str) -> str:
        return cls.APP_DETAIL.format(slug=slug)
    
    @classmethod
    def all_app_tags(cls, slug: str) -> List[str]:
        return [cls.APPS, cls.APP_DETAIL.format(slug=slug), cls.SEARCH]
