"""Pytest configuration and fixtures."""
import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, MagicMock

from app.main import app
from app.core.config import settings


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_supabase():
    """Create a mock Supabase client."""
    mock = Mock()
    mock.table = Mock(return_value=mock)
    mock.select = Mock(return_value=mock)
    mock.insert = Mock(return_value=mock)
    mock.update = Mock(return_value=mock)
    mock.delete = Mock(return_value=mock)
    mock.eq = Mock(return_value=mock)
    mock.in_ = Mock(return_value=mock)
    mock.order = Mock(return_value=mock)
    mock.limit = Mock(return_value=mock)
    mock.offset = Mock(return_value=mock)
    mock.execute = Mock(return_value=Mock())
    return mock


@pytest.fixture
def sample_app():
    """Sample app data for testing."""
    return {
        "id": "123e4567-e89b-12d3-a456-426614174000",
        "slug": "kumpulan",
        "name": "Kumpulan",
        "tagline": "Group buying for enterprise procurement",
        "description": "# Kumpulan\n\nGroup buying platform for enterprise procurement.",
        "category": "Procurement",
        "developer": "SourceSage",
        "icon_url": "https://example.com/icon.png",
        "screenshots": ["https://example.com/ss1.png"],
        "rating_avg": 4.5,
        "rating_count": 128,
        "install_count": 1024,
        "is_published": True,
        "integration_guide_url": "https://docs.example.com/kumpulan",
        "created_at": "2024-01-01T00:00:00Z",
        "updated_at": "2024-01-01T00:00:00Z"
    }


@pytest.fixture
def sample_apps_list(sample_app):
    """Sample list of apps for testing."""
    return [
        sample_app,
        {
            **sample_app,
            "id": "223e4567-e89b-12d3-a456-426614174001",
            "slug": "procure-analytics",
            "name": "ProcureAnalytics",
            "tagline": "AI-powered procurement analytics",
            "category": "Analytics",
            "rating_avg": 4.8,
            "install_count": 512
        },
        {
            **sample_app,
            "id": "323e4567-e89b-12d3-a456-426614174002",
            "slug": "invoice-sync",
            "name": "InvoiceSync",
            "tagline": "Automated invoice synchronization",
            "category": "Finance",
            "rating_avg": 4.2,
            "install_count": 256
        }
    ]
