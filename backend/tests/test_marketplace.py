"""Tests for marketplace API endpoints."""
import pytest
from unittest.mock import Mock, patch, AsyncMock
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
    
    def test_liveness_check(self, client):
        """Liveness probe should return 200."""
        response = client.get("/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
    
    def test_readiness_check(self, client):
        """Readiness probe should check dependencies."""
        with patch("app.main.health_checker") as mock_health:
            mock_health.check_readiness = AsyncMock(return_value={
                "status": "healthy",
                "timestamp": "2024-01-01T00:00:00Z",
                "message": "Ready"
            })
            response = client.get("/health/ready")
            assert response.status_code == 200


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


class TestSecurityHeaders:
    """Tests for security headers."""
    
    def test_security_headers_present(self, client):
        """All security headers should be present."""
        response = client.get("/health")
        
        assert response.headers.get("X-Content-Type-Options") == "nosniff"
        assert response.headers.get("X-Frame-Options") == "DENY"
        assert response.headers.get("X-XSS-Protection") == "1; mode=block"
        assert response.headers.get("Referrer-Policy") == "strict-origin-when-cross-origin"


class TestGetApps:
    """Tests for GET /marketplace/apps endpoint."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_returns_list(self, mock_get_supabase, client, sample_apps_list):
        """Should return list of published apps."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "description": "# Kumpulan",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "is_featured": True,
                "featured_order": 1,
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            },
            {
                "id": "223e4567-e89b-12d3-a456-426614174001",
                "name": "ProcureAnalytics",
                "slug": "procure-analytics",
                "short_description": "AI-powered procurement analytics",
                "description": "# ProcureAnalytics",
                "logo_url": "https://example.com/icon2.png",
                "average_rating": 4.8,
                "review_count": 64,
                "install_count": 512,
                "pricing_type": "paid",
                "is_featured": False,
                "created_at": "2024-01-02T00:00:00Z",
                "updated_at": "2024-01-02T00:00:00Z",
                "app_categories": {"name": "Analytics", "slug": "analytics"}
            },
            {
                "id": "323e4567-e89b-12d3-a456-426614174002",
                "name": "InvoiceSync",
                "slug": "invoice-sync",
                "short_description": "Automated invoice synchronization",
                "description": "# InvoiceSync",
                "logo_url": "https://example.com/icon3.png",
                "average_rating": 4.2,
                "review_count": 32,
                "install_count": 256,
                "pricing_type": "free",
                "is_featured": False,
                "created_at": "2024-01-03T00:00:00Z",
                "updated_at": "2024-01-03T00:00:00Z",
                "app_categories": {"name": "Finance", "slug": "finance"}
            }
        ]
        mock_response.count = 3
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 3
        assert len(data["items"]) == 3
        assert data["items"][0]["slug"] == "kumpulan"
        # Check for new fields
        assert "is_featured" in data["items"][0]
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_category_filter(self, mock_get_supabase, client):
        """Should filter apps by category."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "description": "# Kumpulan",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "is_featured": False,
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            }
        ]
        mock_response.count = 1
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps?category=procurement")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_search(self, mock_get_supabase, client):
        """Should search apps by query."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {
                "id": "123e4567-e89b-12d3-a456-426614174000",
                "name": "Kumpulan",
                "slug": "kumpulan",
                "short_description": "Group buying for enterprise procurement",
                "description": "# Kumpulan",
                "logo_url": "https://example.com/icon.png",
                "average_rating": 4.5,
                "review_count": 128,
                "install_count": 1024,
                "pricing_type": "free",
                "is_featured": False,
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": "2024-01-01T00:00:00Z",
                "app_categories": {"name": "Procurement", "slug": "procurement"}
            }
        ]
        mock_response.count = 1
        mock_supabase.table.return_value.select.return_value.eq.return_value.or_.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps?search=kumpulan")
        
        assert response.status_code == 200
        data = response.json()
        assert data["total"] == 1
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_search_sanitization(self, mock_get_supabase, client):
        """Should sanitize search queries."""
        # Test with potentially malicious input
        response = client.get("/marketplace/apps?search=test%3Cscript%3Ealert(1)%3C/script%3E")
        
        # Should not crash, returns 200 even if no results
        assert response.status_code == 200
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_with_sort(self, mock_get_supabase, client):
        """Should sort apps by specified field."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_response.count = 0
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps?sort_by=top_rated")
        
        assert response.status_code == 200
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_invalid_sort(self, mock_get_supabase, client):
        """Should reject invalid sort parameter."""
        response = client.get("/marketplace/apps?sort_by=invalid_sort")
        
        assert response.status_code == 422
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_apps_empty_result(self, mock_get_supabase, client):
        """Should handle empty results gracefully."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_response.count = 0
        mock_supabase.table.return_value.select.return_value.eq.return_value.or_.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps?search=nonexistent")
        
        assert response.status_code == 200
        data = response.json()
        assert data["items"] == []
        assert data["total"] == 0


class TestGetAppBySlug:
    """Tests for GET /marketplace/apps/{slug} endpoint."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_app_by_slug_success(self, mock_get_supabase, client):
        """Should return app details for valid slug."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = {
            "id": "123e4567-e89b-12d3-a456-426614174000",
            "name": "Kumpulan",
            "slug": "kumpulan",
            "short_description": "Group buying for enterprise procurement",
            "description": "# Kumpulan\n\nGroup buying platform for enterprise procurement.",
            "logo_url": "https://example.com/icon.png",
            "website_url": "https://example.com",
            "average_rating": 4.5,
            "review_count": 128,
            "install_count": 1024,
            "pricing_type": "free",
            "pricing_details": None,
            "key_features": ["Feature 1", "Feature 2"],
            "screenshots": ["https://example.com/ss1.png"],
            "demo_video_url": None,
            "support_email": "support@example.com",
            "documentation_url": "https://docs.example.com",
            "privacy_policy_url": "https://example.com/privacy",
            "terms_of_service_url": "https://example.com/tos",
            "version": "1.0.0",
            "created_at": "2024-01-01T00:00:00Z",
            "updated_at": "2024-01-01T00:00:00Z",
            "app_categories": {"name": "Procurement", "slug": "procurement"}
        }
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.single.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps/kumpulan")
        
        assert response.status_code == 200
        data = response.json()
        assert data["slug"] == "kumpulan"
        assert data["name"] == "Kumpulan"
        # Check new fields
        assert "privacy_policy_url" in data
        assert "version" in data
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_app_by_slug_not_found(self, mock_get_supabase, client):
        """Should return 404 for non-existent slug."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = None
        mock_supabase.table.return_value.select.return_value.eq.return_value.eq.return_value.single.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps/nonexistent")
        
        assert response.status_code == 404
    
    def test_get_app_by_slug_invalid_slug(self, client):
        """Should reject invalid slug format."""
        response = client.get("/marketplace/apps/Invalid-Slug-123!")
        
        assert response.status_code == 422


class TestGetCategories:
    """Tests for GET /marketplace/categories endpoint."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_get_categories_returns_list(self, mock_get_supabase, client):
        """Should return list of categories."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = [
            {"id": "1", "slug": "procurement", "name": "Procurement", "description": "Procurement apps", "icon_url": None, "display_order": 1, "color": "#FF5733", "apps": [{"count": 5}]},
            {"id": "2", "slug": "analytics", "name": "Analytics", "description": "Analytics apps", "icon_url": None, "display_order": 2, "color": "#33FF57", "apps": [{"count": 3}]},
        ]
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/categories")
        
        assert response.status_code == 200
        data = response.json()
        assert len(data["items"]) == 2
        # Check new fields
        assert "display_order" in data["items"][0]
        assert "color" in data["items"][0]


class TestCacheHeaders:
    """Tests for cache headers."""
    
    @patch("app.services.marketplace_service.get_supabase_client")
    def test_apps_cache_headers(self, mock_get_supabase, client):
        """Should include cache headers for apps list."""
        mock_supabase = Mock()
        mock_response = Mock()
        mock_response.data = []
        mock_response.count = 0
        mock_supabase.table.return_value.select.return_value.eq.return_value.order.return_value.range.return_value.execute.return_value = mock_response
        mock_get_supabase.return_value = mock_supabase
        
        response = client.get("/marketplace/apps")
        
        assert response.status_code == 200
        assert "Cache-Control" in response.headers
        assert "X-Total-Count" in response.headers
