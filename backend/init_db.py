#!/usr/bin/env python3
"""Initialize database with sample data."""
import asyncio
from datetime import datetime, timezone

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

from app.core.config import settings
from app.models.app import App
from app.models.category import Category
from app.models.install import UserInstall

# Create engine
engine = create_engine(settings.database_url, echo=True)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def init_database():
    """Initialize database with tables and sample data."""
    print("=" * 60)
    print("Initializing Marketplace Database")
    print("=" * 60)
    print()

    # Create tables
    print("Creating tables...")
    with engine.begin() as conn:
        # Create apps table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS apps (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                slug VARCHAR(100) NOT NULL UNIQUE,
                logo_url VARCHAR(500),
                developer_name VARCHAR(255),
                website_url VARCHAR(500),
                description TEXT,
                key_features TEXT[],
                screenshots TEXT[],
                average_rating DECIMAL(3, 1),
                review_count INTEGER DEFAULT 0,
                install_count INTEGER DEFAULT 0,
                category_id VARCHAR(36),
                created_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3),
                updated_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

                CONSTRAINT fk_apps_category FOREIGN KEY (category_id)
                    REFERENCES categories(id) ON DELETE SET NULL
            );
        """))

        # Create categories table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS categories (
                id VARCHAR(36) PRIMARY KEY,
                name VARCHAR(255) NOT NULL,
                slug VARCHAR(100) NOT NULL UNIQUE,
                icon_url VARCHAR(500),
                description TEXT
            );
        """))

        # Create user_installs table
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS user_installs (
                id VARCHAR(36) PRIMARY KEY,
                user_id VARCHAR(255) NOT NULL,
                app_slug VARCHAR(100) NOT NULL,
                installed_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

                CONSTRAINT ix_user_installs_user_app UNIQUE (user_id, app_slug)
            );
        """))

        # Create indexes
        conn.execute(text("""
            CREATE INDEX IF NOT EXISTS ix_user_installs_user_id ON user_installs(user_id);
            CREATE INDEX IF NOT EXISTS ix_user_installs_app_slug ON user_installs(app_slug);
            CREATE INDEX IF NOT EXISTS ix_user_installs_installed_at ON user_installs(installed_at);
        """))

    print("✅ Tables created successfully")
    print()

    # Seed categories
    print("Seeding categories...")
    with engine.begin() as conn:
        categories = [
            ("Productivity", "productivity", "https://example.com/icon-productivity.png", "Tools to boost productivity"),
            ("Finance", "finance", "https://example.com/icon-finance.png", "Financial management tools"),
            ("Analytics", "analytics", "https://example.com/icon-analytics.png", "Analytics and reporting tools"),
            ("Communication", "communication", "https://example.com/icon-communication.png", "Communication tools"),
        ]

        for name, slug, icon_url, description in categories:
            conn.execute(text("""
                INSERT INTO categories (id, name, slug, icon_url, description)
                VALUES (:id, :name, :slug, :icon_url, :description)
                ON CONFLICT(slug) DO NOTHING
            """), {
                "id": str(id),
                "name": name,
                "slug": slug,
                "icon_url": icon_url,
                "description": description,
            })

    print("✅ Categories seeded successfully")
    print()

    # Seed apps
    print("Seeding apps...")
    with engine.begin() as conn:
        apps = [
            {
                "id": "1",
                "name": "Invoice App",
                "slug": "invoice-app",
                "logo_url": "https://example.com/invoice-app-logo.png",
                "developer_name": "Invoice Corp",
                "website_url": "https://invoiceapp.example.com",
                "description": "Create and manage invoices easily with our simple, intuitive interface.",
                "key_features": ["Easy invoice creation", "Invoice tracking", "Payment reminders", "Export to PDF"],
                "screenshots": [],
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 342,
                "category_id": "1",
            },
            {
                "id": "2",
                "name": "Report Generator",
                "slug": "report-generator",
                "logo_url": "https://example.com/report-generator-logo.png",
                "developer_name": "Report Gen Inc",
                "website_url": "https://reportgen.example.com",
                "description": "Generate professional reports from your data with just a few clicks.",
                "key_features": ["Custom report templates", "Data visualization", "Export to multiple formats", "Scheduled reports"],
                "screenshots": [],
                "average_rating": 4.2,
                "review_count": 89,
                "install_count": 156,
                "category_id": "1",
            },
            {
                "id": "3",
                "name": "Finance Tracker",
                "slug": "finance-tracker",
                "logo_url": "https://example.com/finance-tracker-logo.png",
                "developer_name": "Finance Tools",
                "website_url": "https://financetracker.example.com",
                "description": "Track your expenses, income, and savings in one place.",
                "key_features": ["Expense categorization", "Income tracking", "Budget alerts", "Financial reports"],
                "screenshots": [],
                "average_rating": 4.7,
                "review_count": 203,
                "install_count": 456,
                "category_id": "2",
            },
            {
                "id": "4",
                "name": "Analytics Dashboard",
                "slug": "analytics-dashboard",
                "logo_url": "https://example.com/analytics-dashboard-logo.png",
                "developer_name": "Analytics Pro",
                "website_url": "https://analytics.example.com",
                "description": "Get insights from your data with our powerful analytics dashboard.",
                "key_features": ["Real-time analytics", "Custom widgets", "Data export", "Integration with other tools"],
                "screenshots": [],
                "average_rating": 4.3,
                "review_count": 76,
                "install_count": 234,
                "category_id": "3",
            },
        ]

        for app_data in apps:
            conn.execute(text("""
                INSERT INTO apps (id, name, slug, logo_url, developer_name, website_url,
                                 description, key_features, screenshots, average_rating,
                                 review_count, install_count, category_id)
                VALUES (:id, :name, :slug, :logo_url, :developer_name, :website_url,
                        :description, :key_features, :screenshots, :average_rating,
                        :review_count, :install_count, :category_id)
                ON CONFLICT(slug) DO NOTHING
            """), app_data)

    print("✅ Apps seeded successfully")
    print()

    # Verify
    print("Verifying data...")
    with engine.connect() as conn:
        result = conn.execute(text("SELECT COUNT(*) FROM apps"))
        app_count = result.scalar()

        result = conn.execute(text("SELECT COUNT(*) FROM categories"))
        category_count = result.scalar()

        result = conn.execute(text("SELECT slug, install_count FROM apps"))
        apps_data = result.fetchall()

        print(f"  Total apps: {app_count}")
        print(f"  Total categories: {category_count}")
        print(f"  Apps with install counts:")
        for slug, install_count in apps_data:
            print(f"    - {slug}: {install_count} installs")
    print()

    print("=" * 60)
    print("✅ Database initialization complete!")
    print("=" * 60)


if __name__ == "__main__":
    init_database()
