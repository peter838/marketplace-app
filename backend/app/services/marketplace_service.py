"""Marketplace service layer with Supabase integration."""
from app.db.supabase import get_supabase_client
from app.schemas.marketplace import (
    AppDetail,
    AppListResponse,
    AppSummary,
    CategoryItem,
    CategoryList,
)


def get_marketplace_service():
    """Dependency to get marketplace service."""
    return MarketplaceService()


class MarketplaceService:
    """Service for marketplace browsing functionality."""

    def __init__(self, supabase_client=None):
        """Initialize with optional supabase client for testing."""
        self._supabase = supabase_client

    def _get_db(self):
        """Get supabase client - uses injected client or global."""
        if self._supabase is not None:
            return self._supabase
        return get_supabase_client()

    # Alias methods for test compatibility
    def get_apps(self, limit: int = 12, offset: int = 0, category: str | None = None, search: str | None = None, sort_by: str = "newest", sort_order: str = "desc"):
        """Legacy method for test compatibility."""
        import asyncio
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
        import asyncio
        try:
            return asyncio.run(self._async_get_app_by_slug(slug))
        except ValueError:
            return None

    def get_categories(self):
        """Legacy method for test compatibility."""
        import asyncio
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
        """List apps with filtering and pagination from Supabase."""
        db = self._get_db()
        
        # Build query
        query = db.table("apps").select(
            "*, app_categories!inner(name, slug)",
            count="exact"
        ).eq("status", "approved")
        
        # Filter by category
        if category_slug:
            query = query.eq("app_categories.slug", category_slug)
        
        # Filter by search
        if search:
            query = query.or_(f"name.ilike.%{search}%,short_description.ilike.%{search}%")
        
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
        
        response = query.execute()
        
        # Transform data
        items = []
        for app in response.data:
            items.append(AppSummary(
                id=str(app["id"]),
                name=app["name"],
                slug=app["slug"],
                short_description=app["short_description"] or "",
                developer_name="SourceSage",  # TODO: Join with users table
                category_name=app["app_categories"]["name"],
                logo_url=app["logo_url"],
                average_rating=float(app["average_rating"] or 0),
                review_count=app["review_count"] or 0,
                install_count=app["install_count"] or 0,
                pricing_type=app["pricing_type"] or "free",
            ))
        
        total = response.count or 0
        pages = (total + per_page - 1) // per_page
        
        return AppListResponse(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )

    async def _async_get_app_by_slug(self, slug: str) -> AppDetail:
        """Async implementation of get_app_by_slug."""
        db = self._get_db()
        
        response = db.table("apps").select(
            "*, app_categories!inner(name, slug)"
        ).eq("slug", slug).eq("status", "approved").single().execute()
        
        if not response.data:
            raise ValueError(f"App with slug '{slug}' not found")
        
        app = response.data
        
        return AppDetail(
            id=str(app["id"]),
            name=app["name"],
            slug=app["slug"],
            short_description=app["short_description"] or "",
            description=app["description"],
            developer_name="SourceSage",  # TODO: Join with users table
            category_name=app["app_categories"]["name"],
            logo_url=app["logo_url"],
            website_url=app["website_url"],
            average_rating=float(app["average_rating"] or 0),
            review_count=app["review_count"] or 0,
            install_count=app["install_count"] or 0,
            pricing_type=app["pricing_type"] or "free",
            pricing_details=app["pricing_details"],
            key_features=app["key_features"] or [],
            screenshots=app["screenshots"] or [],
            demo_video_url=app["demo_video_url"],
            support_email=app["support_email"],
            documentation_url=app["documentation_url"],
            created_at=app["created_at"],
            updated_at=app["updated_at"],
        )

    async def get_app_by_slug_async(self, slug: str) -> AppDetail:
        """Get app by slug from Supabase."""
        return await self._async_get_app_by_slug(slug)

    async def list_categories(self) -> CategoryList:
        """List all categories with app counts from Supabase."""
        db = self._get_db()
        
        # Get categories with app counts
        response = db.table("app_categories").select(
            "*, apps(count)"
        ).eq("is_active", True).order("display_order").execute()
        
        items = []
        for cat in response.data:
            items.append(CategoryItem(
                id=str(cat["id"]),
                slug=cat["slug"],
                name=cat["name"],
                description=cat["description"],
                icon_url=cat["icon_url"],
                app_count=cat["apps"][0]["count"] if cat["apps"] else 0,
            ))
        
        return CategoryList(items=items)

    def create_app(self, data: dict) -> dict | None:
        """Create a new app (admin only)."""
        db = self._get_db()
        
        # Check if slug already exists
        existing = db.table("apps").select("id").eq("slug", data["slug"]).execute()
        if existing.data:
            return None
        
        response = db.table("apps").insert(data).execute()
        if response.data:
            return self._transform_app_response(response.data[0])
        return None

    def update_app(self, slug: str, data: dict) -> dict | None:
        """Update an existing app (admin only)."""
        db = self._get_db()
        
        response = db.table("apps").update(data).eq("slug", slug).execute()
        if response.data:
            return self._transform_app_response(response.data[0])
        return None

    def delete_app(self, slug: str) -> bool:
        """Delete an app (admin only)."""
        db = self._get_db()
        
        response = db.table("apps").delete().eq("slug", slug).execute()
        return len(response.data) > 0

    def _transform_app_response(self, app: dict) -> dict:
        """Transform app data for API response."""
        return {
            "id": str(app["id"]),
            "name": app["name"],
            "slug": app["slug"],
            "short_description": app.get("short_description", ""),
            "description": app.get("description"),
            "developer_name": "SourceSage",
            "category_name": "",  # Would need join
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
