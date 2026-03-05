"""Tests for marketplace API endpoints."""
import pytest
from unittest.mock import Mock, patch
from fastapi.testclient import TestClient

from app.main import app


class TestHealthEndpoint:
    """Tests for health check endpoint."""
    
    def test_health_check_returns_200(self, client):
        """Health check should return 200 with status."""
        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
        assert "version" in data


class TestRootEndpoint:
    """Tests for root endpoint."""
    
    def test_root_returns_app_info(self, client):
        """Root should return app name and version."""
        response = client.get("/")
        assert response.status_code == 200
        data = response.json()
        assert "name" in data
        assert "version" in data
        assert "docs" in data


class TestGetApps:
    """Tests for GET /marketplace/apps endpoint."""
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_apps_returns_list(self, mock_get_service, client, sample_apps_list):
        """Should return list of published apps."""
        mock_service = Mock()
        mock_service.get_apps.return_value = sample_apps_list
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert data[0]["slug"] == "kumpulan"
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_apps_with_category_filter(self, mock_get_service, client, sample_apps_list):
        """Should filter apps by category."""
        mock_service = Mock()
        mock_service.get_apps.return_value = [sample_apps_list[0]]  # Only Procurement
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps?category=Procurement")
        
        assert response.status_code == 200
        mock_service.get_apps.assert_called_once()
        call_kwargs = mock_service.get_apps.call_args[1]
        assert call_kwargs.get("category") == "Procurement"
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_apps_with_search(self, mock_get_service, client, sample_apps_list):
        """Should search apps by query."""
        mock_service = Mock()
        mock_service.get_apps.return_value = [sample_apps_list[0]]
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps?search=kumpulan")
        
        assert response.status_code == 200
        call_kwargs = mock_service.get_apps.call_args[1]
        assert call_kwargs.get("search") == "kumpulan"
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_apps_with_sort(self, mock_get_service, client, sample_apps_list):
        """Should sort apps by specified field."""
        mock_service = Mock()
        mock_service.get_apps.return_value = sample_apps_list
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps?sort_by=rating&sort_order=desc")
        
        assert response.status_code == 200
        call_kwargs = mock_service.get_apps.call_args[1]
        assert call_kwargs.get("sort_by") == "rating"
        assert call_kwargs.get("sort_order") == "desc"
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_apps_empty_result(self, mock_get_service, client):
        """Should handle empty results gracefully."""
        mock_service = Mock()
        mock_service.get_apps.return_value = []
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps?search=nonexistent")
        
        assert response.status_code == 200
        assert response.json() == []


class TestGetAppBySlug:
    """Tests for GET /marketplace/apps/{slug} endpoint."""
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_app_by_slug_success(self, mock_get_service, client, sample_app):
        """Should return app details for valid slug."""
        mock_service = Mock()
        mock_service.get_app_by_slug.return_value = sample_app
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps/kumpulan")
        
        assert response.status_code == 200
        data = response.json()
        assert data["slug"] == "kumpulan"
        assert data["name"] == "Kumpulan"
        assert "description" in data
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_app_by_slug_not_found(self, mock_get_service, client):
        """Should return 404 for non-existent slug."""
        mock_service = Mock()
        mock_service.get_app_by_slug.return_value = None
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/apps/nonexistent")
        
        assert response.status_code == 404
        assert "detail" in response.json()


class TestGetCategories:
    """Tests for GET /marketplace/categories endpoint."""
    
    @patch("app.api.marketplace.get_marketplace_service")
    def test_get_categories_returns_list(self, mock_get_service, client):
        """Should return list of categories."""
        mock_service = Mock()
        mock_service.get_categories.return_value = [
            {"name": "Procurement", "count": 5},
            {"name": "Analytics", "count": 3},
            {"name": "Finance", "count": 2}
        ]
        mock_get_service.return_value = mock_service
        
        response = client.get("/marketplace/categories")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data) == 3
        assert data[0]["name"] == "Procurement"
        assert "count" in data[0]
