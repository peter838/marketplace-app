"""Supabase client with connection pooling and retry logic."""
from functools import lru_cache
from typing import Optional

from supabase import Client, create_client
from tenacity import (
    retry,
    retry_if_exception_type,
    stop_after_attempt,
    wait_exponential,
    before_sleep_log
)

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Connection pool configuration
MAX_RETRIES = 3
MIN_WAIT = 1  # seconds
MAX_WAIT = 10  # seconds


class SupabaseClientPool:
    """Managed Supabase client pool with retry logic."""
    
    def __init__(self):
        self._client: Optional[Client] = None
        self._admin_client: Optional[Client] = None
        self._initialized = False
    
    def _create_client(self, url: str, key: str) -> Client:
        """Create a new Supabase client."""
        return create_client(
            url,
            key,
            options={
                "timeout": 30,
            }
        )
    
    def get_client(self) -> Client:
        """Get or create standard Supabase client."""
        if self._client is None:
            if not settings.SUPABASE_URL or not settings.SUPABASE_KEY:
                raise RuntimeError("Supabase URL and key must be configured")
            
            self._client = self._create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_KEY
            )
            logger.info("Supabase client initialized")
        
        return self._client
    
    def get_admin_client(self) -> Client:
        """Get or create Supabase admin client with service role key."""
        if self._admin_client is None:
            if not settings.SUPABASE_URL or not settings.SUPABASE_SERVICE_KEY:
                raise RuntimeError("Supabase URL and service key must be configured")
            
            self._admin_client = self._create_client(
                settings.SUPABASE_URL,
                settings.SUPABASE_SERVICE_KEY
            )
            logger.info("Supabase admin client initialized")
        
        return self._admin_client
    
    def reset(self):
        """Reset client connections (useful for testing)."""
        self._client = None
        self._admin_client = None
        logger.info("Supabase clients reset")


# Global pool instance
_pool = SupabaseClientPool()


def get_supabase_client() -> Client:
    """Get cached Supabase client."""
    return _pool.get_client()


def get_supabase_admin_client() -> Client:
    """Get Supabase admin client with service role key."""
    return _pool.get_admin_client()


def reset_supabase_clients():
    """Reset all Supabase client connections."""
    _pool.reset()


# Retry wrapper for database operations
@retry(
    retry=retry_if_exception_type((TimeoutError, ConnectionError)),
    stop=stop_after_attempt(MAX_RETRIES),
    wait=wait_exponential(multiplier=1, min=MIN_WAIT, max=MAX_WAIT),
    reraise=True
)
def execute_with_retry(func, *args, **kwargs):
    """Execute a function with retry logic."""
    return func(*args, **kwargs)


# Query builders with SQL injection protection
def build_search_filter(query, search_term: Optional[str], columns: list = None):
    """
    Build safe search filter with SQL injection protection.
    
    Args:
        query: Supabase query builder
        search_term: Search term to filter by
        columns: List of columns to search (default: name, short_description)
    
    Returns:
        Modified query with search filter applied
    """
    if not search_term:
        return query
    
    # Sanitize search term
    sanitized = search_term.strip()
    if not sanitized:
        return query
    
    # Limit length
    max_length = 100
    if len(sanitized) > max_length:
        sanitized = sanitized[:max_length]
    
    # Escape special characters for ilike
    # Supabase/postgREST handles parameter binding, but we still sanitize
    sanitized = sanitized.replace("%", "\\%").replace("_", "\\_")
    
    columns = columns or ["name", "short_description"]
    
    # Build OR conditions for search
    conditions = [f"{col}.ilike.%{sanitized}%" for col in columns]
    
    return query.or_(",".join(conditions))


def build_category_filter(query, category_slug: Optional[str]):
    """Build safe category filter."""
    if not category_slug:
        return query
    
    # Validate slug format
    import re
    if not re.match(r'^[a-z0-9-]+$', category_slug) or len(category_slug) > 50:
        logger.warning("Invalid category slug format", slug=category_slug)
        return query
    
    return query.eq("app_categories.slug", category_slug)
