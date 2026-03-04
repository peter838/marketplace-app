"""Marketplace service layer."""
from app.schemas.marketplace import (
    AppDetail,
    AppListResponse,
    AppSummary,
    CategoryItem,
    CategoryList,
)


class MarketplaceService:
    """Service for marketplace browsing functionality."""

    # Sample data for MVP - will be replaced with Supabase queries
    SAMPLE_APPS = [
        {
            "id": "app-001",
            "name": "Kumpulan",
            "slug": "kumpulan",
            "short_description": "Group buying made simple for procurement teams",
            "description": "Kumpulan enables group buying and consolidated purchasing across multiple buyers. Save costs by pooling orders together and negotiating better rates with suppliers.\n\nFeatures:\n- Create and manage buying groups\n- Invite team members and external buyers\n- Consolidate orders automatically\n- Track savings and group performance",
            "developer_name": "SourceSage",
            "category_name": "Sourcing & Procurement",
            "logo_url": "https://placehold.co/128x128/2563eb/ffffff?text=K",
            "average_rating": 4.5,
            "review_count": 125,
            "install_count": 1250,
            "pricing_type": "freemium",
            "key_features": ["Group buying", "Order consolidation", "Savings tracking", "Team collaboration"],
            "screenshots": [
                "https://placehold.co/800x450/2563eb/ffffff?text=Dashboard",
                "https://placehold.co/800x450/2563eb/ffffff?text=Groups",
                "https://placehold.co/800x450/2563eb/ffffff?text=Orders"
            ],
            "website_url": "https://kumpulan.sourcesage.co",
            "support_email": "support@sourcesage.co",
            "documentation_url": "https://docs.sourcesage.co/kumpulan",
            "created_at": "2024-01-15T00:00:00Z",
            "updated_at": "2024-03-01T00:00:00Z",
        },
        {
            "id": "app-002",
            "name": "ProcureAnalytics",
            "slug": "procure-analytics",
            "short_description": "Advanced analytics for procurement decisions",
            "description": "Get deep insights into your procurement data with ProcureAnalytics. Visualize spending patterns, identify cost-saving opportunities, and make data-driven decisions.\n\nFeatures:\n- Interactive dashboards\n- Spend analysis and categorization\n- Supplier performance metrics\n- Custom report builder",
            "developer_name": "SourceSage",
            "category_name": "Analytics & Reporting",
            "logo_url": "https://placehold.co/128x128/059669/ffffff?text=PA",
            "average_rating": 4.2,
            "review_count": 89,
            "install_count": 890,
            "pricing_type": "paid",
            "key_features": ["Interactive dashboards", "Spend analysis", "Supplier metrics", "Custom reports"],
            "screenshots": [
                "https://placehold.co/800x450/059669/ffffff?text=Analytics",
                "https://placehold.co/800x450/059669/ffffff?text=Reports"
            ],
            "website_url": "https://analytics.sourcesage.co",
            "support_email": "support@sourcesage.co",
            "documentation_url": "https://docs.sourcesage.co/analytics",
            "created_at": "2024-02-01T00:00:00Z",
            "updated_at": "2024-03-01T00:00:00Z",
        },
        {
            "id": "app-003",
            "name": "InvoiceSync",
            "slug": "invoice-sync",
            "short_description": "Automated invoice processing and reconciliation",
            "description": "Streamline your invoice workflow with InvoiceSync. Automatically match invoices to POs, detect discrepancies, and accelerate payment processing.\n\nFeatures:\n- OCR invoice extraction\n- Automatic PO matching\n- Exception handling\n- ERP integration",
            "developer_name": "SourceSage",
            "category_name": "Payments & Finance",
            "logo_url": "https://placehold.co/128x128/d97706/ffffff?text=IS",
            "average_rating": 4.7,
            "review_count": 210,
            "install_count": 2100,
            "pricing_type": "freemium",
            "key_features": ["OCR extraction", "PO matching", "Exception handling", "ERP integration"],
            "screenshots": [
                "https://placehold.co/800x450/d97706/ffffff?text=Invoices",
                "https://placehold.co/800x450/d97706/ffffff?text=Matching"
            ],
            "website_url": "https://invoicesync.sourcesage.co",
            "support_email": "support@sourcesage.co",
            "documentation_url": "https://docs.sourcesage.co/invoicesync",
            "created_at": "2023-12-01T00:00:00Z",
            "updated_at": "2024-03-01T00:00:00Z",
        },
    ]

    SAMPLE_CATEGORIES = [
        {"id": "cat-001", "slug": "sourcing-procurement", "name": "Sourcing & Procurement", "app_count": 1},
        {"id": "cat-002", "slug": "analytics-reporting", "name": "Analytics & Reporting", "app_count": 1},
        {"id": "cat-003", "slug": "payments-finance", "name": "Payments & Finance", "app_count": 1},
        {"id": "cat-004", "slug": "product-management", "name": "Product Management", "app_count": 0},
        {"id": "cat-005", "slug": "logistics-fulfillment", "name": "Logistics & Fulfillment", "app_count": 0},
    ]

    async def list_apps(
        self,
        *,
        page: int = 1,
        per_page: int = 12,
        category_slug: str | None = None,
        search: str | None = None,
        sort_by: str = "newest",
    ) -> AppListResponse:
        """List apps with filtering and pagination."""
        apps = self.SAMPLE_APPS.copy()

        # Filter by category
        if category_slug:
            apps = [a for a in apps if a["category_name"].lower().replace(" & ", "-").replace(" ", "-") == category_slug]

        # Filter by search
        if search:
            search_lower = search.lower()
            apps = [a for a in apps if search_lower in a["name"].lower() or search_lower in a["short_description"].lower()]

        # Sort
        if sort_by == "newest":
            apps.sort(key=lambda x: x["created_at"], reverse=True)
        elif sort_by == "top_rated":
            apps.sort(key=lambda x: x["average_rating"], reverse=True)
        elif sort_by == "most_installed":
            apps.sort(key=lambda x: x["install_count"], reverse=True)

        # Paginate
        total = len(apps)
        pages = (total + per_page - 1) // per_page
        offset = (page - 1) * per_page
        paginated_apps = apps[offset:offset + per_page]

        return AppListResponse(
            items=[AppSummary.model_validate(app) for app in paginated_apps],
            total=total,
            page=page,
            per_page=per_page,
            pages=pages,
        )

    async def get_app_by_slug(self, slug: str) -> AppDetail:
        """Get app by slug."""
        for app in self.SAMPLE_APPS:
            if app["slug"] == slug:
                return AppDetail.model_validate(app)
        raise ValueError(f"App with slug '{slug}' not found")

    async def list_categories(self) -> CategoryList:
        """List all categories."""
        return CategoryList(
            items=[CategoryItem.model_validate(cat) for cat in self.SAMPLE_CATEGORIES]
        )
