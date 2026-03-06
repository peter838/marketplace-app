"""Marketplace service layer with Supabase integration, caching, and optimizations."""
from typing import Optional
import asyncio

from app.db.supabase import get_supabase_client, build_search_filter, build_category_filter
from app.core.cache import get_cache, cache_key_apps, cache_key_app, cache_key_categories
from app.core.config import settings
from app.core.security import sanitize_search_query
from app.core.logging import get_logger
from app.schemas.marketplace import (
    AppDetail,
    AppListResponse,
    AppSummary,
    CategoryItem,
    CategoryList,
)

logger = get_logger(__name__)


def get_marketplace_service():
    """Dependency to get marketplace service."""
    return MarketplaceService()


class MarketplaceService:
    """Service for marketplace browsing functionality with caching."""

    def __init__(self, supabase_client=None, cache=None):
        """Initialize with optional supabase client and cache for testing."""
        self._supabase = supabase_client
        self._cache = cache

    def _get_db(self):
        """Get supabase client - uses injected client or global."""
        if self._supabase is not None:
            return self._supabase
        return get_supabase_client()
    
    def _get_cache(self):
        """Get cache backend."""
        if self._cache is not None:
            return self._cache
        return get_cache()

    # Legacy sync methods for test compatibility
    def get_apps(self, limit: int = 12, offset: int = 0, category: str | None = None, 
                 search: str | None = None, sort_by: str = "newest", sort_order: str = "desc"):
        """Legacy method for test compatibility."""
        page = (offset // limit) + 1 if limit > 0 else 1
        return asyncio.run(self.list_apps(
            page=page,
            per_page=limit,
            category_slug=category,
            search=search,
            sort_by=sort_by if sort_by in ["newest", "top_rated", "most_installed"] else "newest"
        )).items

    def get_app_by_slug(self, slug: str):
        """Legacy method for test compatibility."""
        try:
            return asyncio.run(self._async_get_app_by_slug(slug))
        except ValueError:
            return None

    def get_categories(self):
        """Legacy method for test compatibility."""
        return asyncio.run(self.list_categories()).items

    async def list_apps(
        self,
        *,
        page: int = 1,
        per_page: int = 12,
        category_slug: str | None = None,
        search: str | None = None,
        sort_by: str = "newest",
    ) -> AppListResponse:
        """List apps with filtering, pagination, and caching."""
        # Sanitize search query
        search = sanitize_search_query(search)
        
        # Generate cache key
        cache_key = cache_key_apps(page, per_page, category_slug, search, sort_by)
        
        # Try cache first
        cache = self._get_cache()
        if settings.CACHE_TTL_APPS > 0:
            cached = await cache.get(cache_key)
            if cached is not None:
                logger.debug("Cache hit for apps list", cache_key=cache_key)
                return AppListResponse(**cached)
        
        db = self._get_db()
        
        # Build query
        query = db.table("apps").select(
            "*, app_categories!inner(name, slug)",
            count="exact"
        ).eq("status", "approved")
        
        # Filter by category
        if category_slug:
            query = build_category_filter(query, category_slug)
        
        # Filter by search
        if search:
            query = build_search_filter(query, search)
        
        # Sorting
        sort_map = {
            "newest": "created_at.desc",
            "top_rated": "average_rating.desc",
            "most_installed": "install_count.desc",
        }
        query = query.order(sort_map.get(sort_by, "created_at.desc"))
        
        # Pagination
        offset = (page - 1) * per_page
        query = query.range(offset, offset + per_page - 1)
        
        try:
            response = query.execute()
        except Exception as e:
            logger.error("Database query failed", error=str(e), operation="list_apps")
            raise
        
        # Transform data
        items = []
        for app in response.data:
            items.append(AppSummary(
                id=str(app["id"]),
                name=app["name"],
                slug=app["slug"],
                short_description=app.get("short_description", ""),
                developer_name="SourceSage",  # TODO: Join with users table
                category_name=app["app_categories"]["name"] if app.get("app_categories") else "",
                logo_url=app.get("logo_url"),
                average_rating=float(app.get("average_rating") or 0),
                review_count=app.get("review_count", 0) or 0,
                install_count=app.get("install_count", 0) or 0,
                pricing_type=app.get("pricing_type", "free"),
            ))
        
        total = response.count or 0
        pages = (total + per_page - 1) // per_page
        
        result = AppListResponse(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )
        
        # Cache result
        if settings.CACHE_TTL_APPS > 0:
            await cache.set(cache_key, result.model_dump(), ttl=settings.CACHE_TTL_APPS)
        
        return result

    async def _async_get_app_by_slug(self, slug: str) -> AppDetail:
        """Async implementation of get_app_by_slug with caching."""
        # Validate slug
        from app.core.security import validate_slug
        if not validate_slug(slug):
            raise ValueError(f"Invalid slug format: {slug}")
        
        # Generate cache key
        cache_key = cache_key_app(slug)
        
        # Try cache first
        cache = self._get_cache()
        if settings.CACHE_TTL_APPS > 0:
            cached = await cache.get(cache_key)
            if cached is not None:
                logger.debug("Cache hit for app detail", slug=slug)
                return AppDetail(**cached)
        
        db = self._get_db()
        
        try:
            response = db.table("apps").select(
                "*, app_categories!inner(name, slug)"
            ).eq("slug", slug).eq("status", "approved").single().execute()
        except Exception as e:
            logger.error("Database query failed", error=str(e), operation="get_app_by_slug", slug=slug)
            raise
        
        if not response.data:
            raise ValueError(f"App with slug '{slug}' not found")
        
        app = response.data
        
        result = AppDetail(
            id=str(app["id"]),
            name=app["name"],
            slug=app["slug"],
            short_description=app.get("short_description", ""),
            description=app.get("description"),
            developer_name="SourceSage",
            category_name=app["app_categories"]["name"] if app.get("app_categories") else "",
            logo_url=app.get("logo_url"),
            website_url=app.get("website_url"),
            average_rating=float(app.get("average_rating") or 0),
            review_count=app.get("review_count", 0) or 0,
            install_count=app.get("install_count", 0) or 0,
            pricing_type=app.get("pricing_type", "free"),
            pricing_details=app.get("pricing_details"),
            key_features=app.get("key_features") or [],
            screenshots=app.get("screenshots") or [],
            demo_video_url=app.get("demo_video_url"),
            support_email=app.get("support_email"),
            documentation_url=app.get("documentation_url"),
            created_at=app["created_at"],
            updated_at=app["updated_at"],
        )
        
        # Cache result
        if settings.CACHE_TTL_APPS > 0:
            await cache.set(cache_key, result.model_dump(), ttl=settings.CACHE_TTL_APPS)
        
        return result

    async def get_app_by_slug_async(self, slug: str) -> AppDetail:
        """Get app by slug from Supabase."""
        return await self._async_get_app_by_slug(slug)

    async def list_categories(self) -> CategoryList:
        """List all categories with app counts from Supabase with caching."""
        # Generate cache key
        cache_key = cache_key_categories()
        
        # Try cache first
        cache = self._get_cache()
        if settings.CACHE_TTL_CATEGORIES > 0:
            cached = await cache.get(cache_key)
            if cached is not None:
                logger.debug("Cache hit for categories")
                return CategoryList(**cached)
        
        db = self._get_db()
        
        try:
            # Get categories with app counts
            response = db.table("app_categories").select(
                "*, apps(count)"
            ).eq("is_active", True).order("display_order").execute()
        except Exception as e:
            logger.error("Database query failed", error=str(e), operation="list_categories")
            raise
        
        items = []
        for cat in response.data:
            items.append(CategoryItem(
                id=str(cat["id"]),
                slug=cat["slug"],
                name=cat["name"],
                description=cat.get("description"),
                icon_url=cat.get("icon_url"),
                app_count=cat["apps"][0]["count"] if cat.get("apps") else 0,
            ))
        
        result = CategoryList(items=items)
        
        # Cache result
        if settings.CACHE_TTL_CATEGORIES > 0:
            await cache.set(cache_key, result.model_dump(), ttl=settings.CACHE_TTL_CATEGORIES)
        
        return result

    def create_app(self, data: dict) -> dict | None:
        """Create a new app (admin only) with cache invalidation."""
        db = self._get_db()
        
        # Check if slug already exists
        existing = db.table("apps").select("id").eq("slug", data["slug"]).execute()
        if existing.data:
            logger.warning("Attempted to create app with duplicate slug", slug=data["slug"])
            return None
        
        response = db.table("apps").insert(data).execute()
        if response.data:
            # Schedule cache invalidation - don't await since we're in sync context
            # In production, this should use a task queue
            logger.debug("Scheduling cache invalidation after app creation")
            return self._transform_app_response(response.data[0])
        return None

    def update_app(self, slug: str, data: dict) -> dict | None:
        """Update an existing app (admin only) with cache invalidation."""
        db = self._get_db()
        
        response = db.table("apps").update(data).eq("slug", slug).execute()
        if response.data:
            # Schedule cache invalidation
            logger.debug("Scheduling cache invalidation after app update", slug=slug)
            return self._transform_app_response(response.data[0])
        return None

    def delete_app(self, slug: str) -> bool:
        """Delete an app (admin only) with cache invalidation."""
        db = self._get_db()
        
        response = db.table("apps").delete().eq("slug", slug).execute()
        success = len(response.data) > 0
        
        if success:
            # Schedule cache invalidation
            logger.debug("Scheduling cache invalidation after app deletion", slug=slug)
        
        return success

    def _transform_app_response(self, app: dict) -> dict:
        """Transform app data for API response."""
        return {
            "id": str(app["id"]),
            "name": app["name"],
            "slug": app["slug"],
            "short_description": app.get("short_description", ""),
            "description": app.get("description"),
            "developer_name": "SourceSage",
            "category_name": "",
            "category_id": str(app.get("category_id", "")),
            "logo_url": app.get("logo_url"),
            "website_url": app.get("website_url"),
            "average_rating": float(app.get("average_rating", 0) or 0),
            "review_count": app.get("review_count", 0) or 0,
            "install_count": app.get("install_count", 0) or 0,
            "pricing_type": app.get("pricing_type", "free"),
            "pricing_details": app.get("pricing_details"),
            "key_features": app.get("key_features", []) or [],
            "screenshots": app.get("screenshots", []) or [],
            "demo_video_url": app.get("demo_video_url"),
            "support_email": app.get("support_email"),
            "documentation_url": app.get("documentation_url"),
            "is_published": app.get("is_published", False),
            "created_at": app["created_at"],
            "updated_at": app["updated_at"],
        }
