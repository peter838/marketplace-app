"""Tests for marketplace service layer."""
import pytest
from unittest.mock import Mock, MagicMock, patch

from app.services.marketplace_service import MarketplaceService


class TestMarketplaceServiceGetApps:
    """Tests for MarketplaceService.list_apps method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_returns_published_only(self, mock_get_supabase, sample_apps_list):
        """Should only return published apps."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            }
        ]
        mock_response.count = 1
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_apps())
        
        assert result.total == 1
        assert len(result.items) == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_pagination(self, mock_get_supabase):
        """Should respect pagination parameters."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_response.count = 0
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_apps(page=1, per_page=2))
        
        assert result.per_page == 2
        assert result.page == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_category_filter(self, mock_get_supabase):
        """Should filter by category."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            }
        ]
        mock_response.count = 1
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_apps(category_slug="procurement"))
        
        assert result.total == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_search(self, mock_get_supabase):
        """Should search by query string."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            }
        ]
        mock_response.count = 1
        mock_supabase.table.return_value.select.return_value.eq.return_value.or_.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_apps(search="kumpulan"))
        
        assert result.total == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_empty_result(self, mock_get_supabase):
        """Should handle empty results."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_response.count = 0
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_apps())
        
        assert result.items == []
        assert result.total == 0


class TestMarketplaceServiceGetAppBySlug:
    """Tests for MarketplaceService.get_app_by_slug method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_app_by_slug_success(self, mock_get_supabase):
        """Should return app for valid slug."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = {
            "id": "123e4567-e89b-12d3-a456-426614174000",
            "name": "Kumpulan",
            "slug": "kumpulan",
            "short_description": "Group buying for enterprise procurement",
            "description": "# Kumpulan",
            "logo_url": "https://example.com/icon.png",
            "website_url": "https://example.com",
            "average_rating": 4.5,
            "review_count": 128,
            "install_count": 1024,
            "pricing_type": "free",
            "pricing_details": None,
            "key_features": [],
            "screenshots": [],
            "demo_video_url": None,
            "support_email": None,
            "documentation_url": None,
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
            "app_categories": {"name": "Procurement", "slug": "procurement"}
        }
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.single.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.get_app_by_slug_async("kumpulan"))
        
        assert result.slug == "kumpulan"
        assert result.name == "Kumpulan"
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_app_by_slug_not_found(self, mock_get_supabase):
        """Should raise ValueError for non-existent slug."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = None
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.single.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        with pytest.raises(ValueError):
            asyncio.run(service.get_app_by_slug_async("nonexistent"))
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_app_by_slug_unpublished(self, mock_get_supabase):
        """Should not return unpublished apps."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = None
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.single.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        with pytest.raises(ValueError):
            asyncio.run(service.get_app_by_slug_async("unpublished-app"))


class TestMarketplaceServiceGetCategories:
    """Tests for MarketplaceService.list_categories method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_categories_returns_list(self, mock_get_supabase):
        """Should return list of categories."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {"id": "1", "slug": "procurement", "name": "Procurement", "description": "Procurement apps", "icon_url": None, "apps": [{"count": 5}]},
            {"id": "2", "slug": "analytics", "name": "Analytics", "description": "Analytics apps", "icon_url": None, "apps": [{"count": 3}]},
        ]
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_categories())
        
        assert len(result.items) == 2
        assert result.items[0].name == "Procurement"
        assert result.items[0].app_count == 5
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_categories_empty(self, mock_get_supabase):
        """Should handle empty categories."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        import asyncio
        result = asyncio.run(service.list_categories())
        
        assert result.items == []


class TestMarketplaceServiceCreateApp:
    """Tests for MarketplaceService.create_app method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_create_app_success(self, mock_get_supabase, sample_app):
        """Should create app with valid data."""
        mock_supabase = Mock()
        # First call checks for existing slug
        existing_response = Mock()
        existing_response.data = []
        # Second call inserts the app
        insert_response = Mock()
        insert_response.data = [sample_app]
        
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = existing_response
        mock_supabase.table.return_value.insert.return_value.execute.return_value = insert_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.create_app(sample_app)
        
        assert result is not None
        assert result["slug"] == sample_app["slug"]
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_create_app_duplicate_slug(self, mock_get_supabase, sample_app):
        """Should return None for duplicate slug."""
        mock_supabase = Mock()
        existing_response = Mock()
        existing_response.data = [{"id": "existing-id"}]
        mock_supabase.table.return_value.select.return_value.eq.return_value.execute.return_value = existing_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.create_app(sample_app)
        
        assert result is None


class TestMarketplaceServiceUpdateApp:
    """Tests for MarketplaceService.update_app method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_update_app_success(self, mock_get_supabase, sample_app):
        """Should update app with valid data."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [sample_app]
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.update_app("kumpulan", {"name": "Updated Name"})
        
        assert result is not None
        assert result["name"] == sample_app["name"]
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_update_app_not_found(self, mock_get_supabase):
        """Should return None for non-existent app."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.table.return_value.update.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.update_app("nonexistent", {"name": "Updated"})
        
        assert result is None


class TestMarketplaceServiceDeleteApp:
    """Tests for MarketplaceService.delete_app method."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_delete_app_success(self, mock_get_supabase):
        """Should delete app successfully."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [{"id": "deleted-id"}]
        mock_supabase.table.return_value.delete.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.delete_app("kumpulan")
        
        assert result is True
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_delete_app_not_found(self, mock_get_supabase):
        """Should return False for non-existent app."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.table.return_value.delete.return_value.eq.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        service = MarketplaceService()
        
        result = service.delete_app("nonexistent")
        
        assert result is False
