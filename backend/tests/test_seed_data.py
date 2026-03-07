"""Tests for data seeding functionality."""
import pytest
from datetime import datetime

from app.core.seed_data import DataSeeder, seeder


class TestDataSeeder:
    """Test DataSeeder class."""
    
    @pytest.fixture
    def seeder(self):
        """Create a fresh seeder instance."""
        return DataSeeder()
    
    def test_categories_defined(self, seeder):
        """Test that categories are defined."""
        assert len(seeder.CATEGORIES) == 10
        assert any(c["slug"] == "sourcing-procurement" for c in seeder.CATEGORIES)
        assert any(c["slug"] == "analytics-reporting" for c in seeder.CATEGORIES)
    
    def test_developer_names_defined(self, seeder):
        """Test that developer names are defined."""
        assert len(seeder.DEVELOPER_NAMES) == 10
        assert "TechFlow Solutions" in seeder.DEVELOPER_NAMES
    
    def test_generate_slug(self, seeder):
        """Test slug generation."""
        assert seeder.generate_slug("Hello World") == "hello-world"
        assert seeder.generate_slug("A & B Company") == "a-and-b-company"
        assert seeder.generate_slug("UPPERCASE") == "uppercase"
    
    def test_generate_app_name(self, seeder):
        """Test app name generation."""
        name = seeder.generate_app_name()
        
        # Should be a combination of prefix + domain + suffix
        assert any(prefix in name for prefix in seeder.APP_PREFIXES)
        assert any(suffix in name for suffix in seeder.APP_SUFFIXES)
    
    def test_generate_description(self, seeder):
        """Test description generation."""
        description = seeder.generate_description("TestApp")
        
        assert "TestApp" in description
        assert len(description) > 20
    
    def test_generate_features(self, seeder):
        """Test feature list generation."""
        features = seeder.generate_features(count=3)
        
        assert len(features) == 3
        assert all(f in seeder.FEATURES for f in features)
        assert len(set(features)) == 3  # All unique
    
    def test_generate_category_data(self, seeder):
        """Test category data generation."""
        categories = seeder.generate_category_data()
        
        assert len(categories) == 10
        
        # Check structure
        cat = categories[0]
        assert "id" in cat
        assert "slug" in cat
        assert "name" in cat
        assert "display_order" in cat
        assert cat["is_active"] is True
    
    def test_generate_developer_data(self, seeder):
        """Test developer data generation."""
        developers = seeder.generate_developer_data(count=5)
        
        assert len(developers) == 5
        
        # Check structure
        dev = developers[0]
        assert "id" in dev
        assert "name" in dev
        assert "email" in dev
        assert "verified" in dev
    
    def test_generate_app_data(self, seeder):
        """Test app data generation."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        
        apps = seeder.generate_app_data(categories, developers, count=10)
        
        assert len(apps) == 10
        
        # Check structure
        app = apps[0]
        assert "id" in app
        assert "name" in app
        assert "slug" in app
        assert "description" in app
        assert "developer_id" in app
        assert "primary_category_id" in app
        assert "status" in app
        assert app["status"] in seeder.APP_STATUSES
    
    def test_generate_app_data_status_distribution(self, seeder):
        """Test that app statuses have expected distribution."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        
        # Generate many apps to check distribution
        apps = seeder.generate_app_data(categories, developers, count=100)
        
        approved_count = sum(1 for a in apps if a["status"] == "approved")
        
        # Should be mostly approved (around 80%)
        assert approved_count > 50
    
    def test_generate_pricing_details_free(self, seeder):
        """Test free pricing details generation."""
        # Force free pricing by manipulating random choice
        original_pricing = seeder.PRICING_TYPES
        seeder.PRICING_TYPES = ["free"]
        
        details = seeder._generate_pricing_details()
        
        seeder.PRICING_TYPES = original_pricing
        
        assert details["type"] == "free"
        assert "description" in details
    
    def test_generate_pricing_details_paid(self, seeder):
        """Test paid pricing details generation."""
        # Force paid pricing
        original_pricing = seeder.PRICING_TYPES
        seeder.PRICING_TYPES = ["paid"]
        
        details = seeder._generate_pricing_details()
        
        seeder.PRICING_TYPES = original_pricing
        
        assert details["type"] == "paid"
        assert "plans" in details
        assert len(details["plans"]) == 2
    
    def test_generate_app_category_mappings(self, seeder):
        """Test app-category mapping generation."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        apps = seeder.generate_app_data(categories, developers, count=5)
        
        mappings = seeder.generate_app_category_mappings(apps, categories)
        
        # Each app should have at least 1 mapping (primary)
        assert len(mappings) >= 5
        
        # Check structure
        mapping = mappings[0]
        assert "app_id" in mapping
        assert "category_id" in mapping
        assert "is_primary" in mapping
        
        # Each app should have exactly one primary mapping
        primary_mappings = [m for m in mappings if m["is_primary"]]
        assert len(primary_mappings) == 5
    
    def test_generate_reviews(self, seeder):
        """Test review generation."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        apps = seeder.generate_app_data(categories, developers, count=5)
        
        # Set all apps to approved for reviews
        for app in apps:
            app["status"] = "approved"
            app["review_count"] = 5
        
        reviews = seeder.generate_reviews(apps, count_per_app=3)
        
        # Should have reviews for approved apps
        assert len(reviews) > 0
        
        # Check structure
        review = reviews[0]
        assert "id" in review
        assert "app_id" in review
        assert "rating" in review
        assert 1 <= review["rating"] <= 5
        assert "review" in review
    
    def test_generate_reviews_skips_non_approved(self, seeder):
        """Test that reviews are not generated for non-approved apps."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        apps = seeder.generate_app_data(categories, developers, count=5)
        
        # Set all apps to pending
        for app in apps:
            app["status"] = "pending"
        
        reviews = seeder.generate_reviews(apps)
        
        assert len(reviews) == 0
    
    @pytest.mark.asyncio
    async def test_seed_all(self, seeder):
        """Test seeding all data."""
        data = await seeder.seed_all()
        
        assert "categories" in data
        assert "developers" in data
        assert "apps" in data
        assert "app_category_mappings" in data
        assert "reviews" in data
        
        assert len(data["categories"]) == 10
        assert len(data["developers"]) == 10
        assert len(data["apps"]) == 50
    
    def test_get_seed_sql(self, seeder):
        """Test SQL generation from seed data."""
        categories = seeder.generate_category_data()
        developers = seeder.generate_developer_data()
        apps = seeder.generate_app_data(categories, developers, count=2)
        
        data = {
            "categories": categories[:2],
            "developers": developers[:2],
            "apps": apps,
            "app_category_mappings": [],
            "reviews": [],
        }
        
        sql = seeder.get_seed_sql(data)
        
        assert "INSERT INTO app_categories" in sql
        assert "INSERT INTO apps" in sql
        assert categories[0]["slug"] in sql


class TestGlobalSeeder:
    """Test global seeder instance."""
    
    def test_seeder_exists(self):
        """Test that global seeder exists."""
        assert seeder is not None
        assert isinstance(seeder, DataSeeder)
