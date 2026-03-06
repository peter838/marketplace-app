"""Pytest configuration and fixtures."""
import pytest
import pytest_asyncio
from fastapi.testclient import TestClient
from unittest.mock import Mock, MagicMock, AsyncMock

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
    mock.range = Mock(return_value=mock)
    mock.or_ = Mock(return_value=mock)
    mock.single = Mock(return_value=mock)
    mock.execute = Mock(return_value=Mock())
    return mock


@pytest.fixture
def mock_cache():
    """Create a mock cache backend."""
    mock = Mock()
    mock.get = AsyncMock(return_value=None)
    mock.set = AsyncMock(return_value=None)
    mock.delete = AsyncMock(return_value=None)
    mock.flush = AsyncMock(return_value=None)
    mock.health_check = AsyncMock(return_value=True)
    return mock


@pytest.fixture
def sample_app():
    """Sample app data for testing."""
    return {
        "id": "123e4567-e89b-12d3-a456-426614174000",
        "slug": "kumpulan",
        "name": "Kumpulan",
        "short_description": "Group buying for enterprise procurement",
        "description": "# Kumpulan\n\nGroup buying platform for enterprise procurement.",
        "category_id": "1",
        "developer_name": "SourceSage",
        "logo_url": "https://example.com/icon.png",
        "screenshots": ["https://example.com/ss1.png"],
        "average_rating": 4.5,
        "review_count": 128,
        "install_count": 1024,
        "pricing_type": "free",
        "is_published": True,
        "is_featured": False,
        "status": "approved",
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
            "short_description": "AI-powered procurement analytics",
            "category": "Analytics",
            "average_rating": 4.8,
            "install_count": 512
        },
        {
            **sample_app,
            "id": "323e4567-e89b-12d3-a456-426614174002",
            "slug": "invoice-sync",
            "name": "InvoiceSync",
            "short_description": "Automated invoice synchronization",
            "category": "Finance",
            "average_rating": 4.2,
            "install_count": 256
        }
    ]


@pytest.fixture
def sample_category():
    """Sample category data for testing."""
    return {
        "id": "1",
        "slug": "procurement",
        "name": "Procurement",
        "description": "Procurement apps",
        "icon_url": "https://example.com/icon.png",
        "display_order": 1,
        "color": "#FF5733",
        "is_active": True,
    }


@pytest.fixture
def admin_token():
    """Generate a valid admin token for testing."""
    from app.core.auth import create_access_token
    
    token = create_access_token(
        data={"sub": "admin-123", "role": "admin", "email": "admin@example.com"}
    )
    return token


@pytest.fixture
def user_token():
    """Generate a valid user token for testing."""
    from app.core.auth import create_access_token
    
    token = create_access_token(
        data={"sub": "user-123", "role": "user", "email": "user@example.com"}
    )
    return token


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset cache before each test."""
    from app.core.cache import _cache_instance
    import app.core.cache as cache_module
    cache_module._cache_instance = None
    yield
    cache_module._cache_instance = None


@pytest.fixture(autouse=True)
def reset_supabase():
    """Reset Supabase clients before each test."""
    from app.db.supabase import _pool
    _pool.reset()
    yield
    _pool.reset()
