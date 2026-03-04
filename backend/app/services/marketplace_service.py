"""Marketplace service layer with Supabase integration."""
from app.db.supabase import get_supabase_client
from app.schemas.marketplace import (
    AppDetail,
    AppListResponse,
    AppSummary,
    CategoryItem,
    CategoryList,
)


class MarketplaceService:
    """Service for marketplace browsing functionality."""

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
        db = get_supabase_client()
        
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

    async def get_app_by_slug(self, slug: str) -> AppDetail:
        """Get app by slug from Supabase."""
        db = get_supabase_client()
        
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

    async def list_categories(self) -> CategoryList:
        """List all categories with app counts from Supabase."""
        db = get_supabase_client()
        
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
