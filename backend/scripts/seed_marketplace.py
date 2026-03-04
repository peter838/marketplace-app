"""Seed marketplace data using Supabase library."""
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from app.db.supabase import get_supabase_admin_client


async def seed_categories(db):
    categories = [
        {"slug": "sourcing-procurement", "name": "Sourcing & Procurement", "description": "Tools for finding suppliers, managing RFQs, and automating procurement", "display_order": 1, "is_active": True},
        {"slug": "analytics-reporting", "name": "Analytics & Reporting", "description": "Sales analytics, dashboards, and business intelligence", "display_order": 2, "is_active": True},
        {"slug": "payments-finance", "name": "Payments & Finance", "description": "Payment processing, invoicing, and financial reporting", "display_order": 3, "is_active": True},
    ]
    for cat in categories:
        existing = db.table("app_categories").select("id").eq("slug", cat["slug"]).execute()
        if not existing.data:
            db.table("app_categories").insert(cat).execute()
            print(f"Created category: {cat['name']}")


async def seed_apps(db):
    cats = db.table("app_categories").select("id, slug").execute()
    cat_map = {c["slug"]: c["id"] for c in cats.data}
    
    apps = [
        {
            "name": "Kumpulan", "slug": "kumpulan",
            "description": "Kumpulan enables group buying...", "short_description": "Group buying made simple",
            "developer_id": "00000000-0000-0000-0000-000000000001",
            "primary_category_id": cat_map.get("sourcing-procurement"),
            "logo_url": "https://placehold.co/128x128/2563eb/ffffff?text=K",
            "status": "approved", "average_rating": 4.5, "review_count": 125, "install_count": 1250,
        },
        {
            "name": "ProcureAnalytics", "slug": "procure-analytics",
            "description": "Advanced analytics...", "short_description": "Analytics for procurement",
            "developer_id": "00000000-0000-0000-0000-000000000001",
            "primary_category_id": cat_map.get("analytics-reporting"),
            "logo_url": "https://placehold.co/128x128/059669/ffffff?text=PA",
            "status": "approved", "average_rating": 4.2, "review_count": 89, "install_count": 890,
        },
        {
            "name": "InvoiceSync", "slug": "invoice-sync",
            "description": "Invoice processing...", "short_description": "Automated invoice processing",
            "developer_id": "00000000-0000-0000-0000-000000000001",
            "primary_category_id": cat_map.get("payments-finance"),
            "logo_url": "https://placehold.co/128x128/d97706/ffffff?text=IS",
            "status": "approved", "average_rating": 4.7, "review_count": 210, "install_count": 2100,
        },
    ]
    for app in apps:
        existing = db.table("apps").select("id").eq("slug", app["slug"]).execute()
        if not existing.data:
            db.table("apps").insert(app).execute()
            print(f"Created app: {app['name']}")


async def main():
    print("Seeding marketplace data...")
    db = get_supabase_admin_client()
    await seed_categories(db)
    await seed_apps(db)
    print("Seeding complete!")


if __name__ == "__main__":
    asyncio.run(main())
