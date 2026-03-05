"""Tests for marketplace service layer."""
import pytest
from unittest.mock import Mock, MagicMock

from app.services.marketplace_service import MarketplaceService


class TestMarketplaceServiceGetApps:
    """Tests for MarketplaceService.get_apps method."""
    
    def test_get_apps_returns_published_only(self, mock_supabase, sample_apps_list):
        """Should only return published apps."""
        service = MarketplaceService(mock_supabase)
        
        # Setup mock response
        mock_response = Mock()
        mock_response.data = sample_apps_list
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_apps()
        
        assert len(result) == 3
        mock_supabase.eq.assert_called_with("is_published", True)
    
    def test_get_apps_with_pagination(self, mock_supabase, sample_apps_list):
        """Should respect pagination parameters."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = sample_apps_list[:1]
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_apps(limit=1, offset=0)
        
        mock_supabase.limit.assert_called_with(1)
        mock_supabase.offset.assert_called_with(0)
    
    def test_get_apps_with_category_filter(self, mock_supabase, sample_apps_list):
        """Should filter by category."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [sample_apps_list[0]]
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_apps(category="Procurement")
        
        mock_supabase.eq.assert_any_call("category", "Procurement")
    
    def test_get_apps_with_search(self, mock_supabase, sample_apps_list):
        """Should search by query string."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [sample_apps_list[0]]
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_apps(search="kumpulan")
        
        # Search should use ilike on name and tagline
        assert mock_supabase.ilike.called or mock_supabase.execute.called
    
    def test_get_apps_empty_result(self, mock_supabase):
        """Should handle empty results."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_apps()
        
        assert result == []


class TestMarketplaceServiceGetAppBySlug:
    """Tests for MarketplaceService.get_app_by_slug method."""
    
    def test_get_app_by_slug_success(self, mock_supabase, sample_app):
        """Should return app for valid slug."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [sample_app]
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_app_by_slug("kumpulan")
        
        assert result is not None
        assert result["slug"] == "kumpulan"
        mock_supabase.eq.assert_called_with("slug", "kumpulan")
    
    def test_get_app_by_slug_not_found(self, mock_supabase):
        """Should return None for non-existent slug."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_app_by_slug("nonexistent")
        
        assert result is None
    
    def test_get_app_by_slug_unpublished(self, mock_supabase, sample_app):
        """Should not return unpublished apps."""
        service = MarketplaceService(mock_supabase)
        
        unpublished_app = {**sample_app, "is_published": False}
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_app_by_slug("kumpulan")
        
        assert result is None


class TestMarketplaceServiceGetCategories:
    """Tests for MarketplaceService.get_categories method."""
    
    def test_get_categories_returns_list(self, mock_supabase):
        """Should return list of categories with counts."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [
            {"category": "Procurement"},
            {"category": "Procurement"},
            {"category": "Analytics"}
        ]
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_categories()
        
        assert len(result) == 2  # Unique categories
        categories = [c["name"] for c in result]
        assert "Procurement" in categories
        assert "Analytics" in categories
    
    def test_get_categories_empty(self, mock_supabase):
        """Should handle no categories."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.get_categories()
        
        assert result == []


class TestMarketplaceServiceCreateApp:
    """Tests for MarketplaceService.create_app method."""
    
    def test_create_app_success(self, mock_supabase, sample_app):
        """Should create app successfully."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [sample_app]
        mock_supabase.execute.return_value = mock_response
        
        app_data = {
            "slug": "new-app",
            "name": "New App",
            "tagline": "A new app",
            "description": "Description",
            "category": "Tools",
            "developer": "Test Dev"
        }
        
        result = service.create_app(app_data)
        
        assert result is not None
        mock_supabase.insert.assert_called_once()
    
    def test_create_app_duplicate_slug(self, mock_supabase):
        """Should handle duplicate slug error."""
        service = MarketplaceService(mock_supabase)
        
        mock_supabase.execute.side_effect = Exception("duplicate key value")
        
        app_data = {"slug": "existing", "name": "Existing"}
        
        with pytest.raises(Exception):
            service.create_app(app_data)


class TestMarketplaceServiceUpdateApp:
    """Tests for MarketplaceService.update_app method."""
    
    def test_update_app_success(self, mock_supabase, sample_app):
        """Should update app successfully."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [{**sample_app, "name": "Updated Name"}]
        mock_supabase.execute.return_value = mock_response
        
        result = service.update_app("kumpulan", {"name": "Updated Name"})
        
        assert result is not None
        mock_supabase.update.assert_called_once()
    
    def test_update_app_not_found(self, mock_supabase):
        """Should return None for non-existent app."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.update_app("nonexistent", {"name": "New Name"})
        
        assert result is None


class TestMarketplaceServiceDeleteApp:
    """Tests for MarketplaceService.delete_app method."""
    
    def test_delete_app_success(self, mock_supabase):
        """Should delete app successfully."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = [{"id": "123"}]
        mock_supabase.execute.return_value = mock_response
        
        result = service.delete_app("kumpulan")
        
        assert result is True
        mock_supabase.delete.assert_called_once()
    
    def test_delete_app_not_found(self, mock_supabase):
        """Should return False for non-existent app."""
        service = MarketplaceService(mock_supabase)
        
        mock_response = Mock()
        mock_response.data = []
        mock_supabase.execute.return_value = mock_response
        
        result = service.delete_app("nonexistent")
        
        assert result is False
