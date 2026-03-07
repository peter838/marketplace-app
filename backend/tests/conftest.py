"""Pytest configuration and fixtures."""
import os
import sys
from unittest.mock import MagicMock, patch

# Mock problematic dependencies before any imports
sys.modules['pyiceberg'] = MagicMock()
sys.modules['pyiceberg.catalog'] = MagicMock()
sys.modules['pyiceberg.catalog.rest'] = MagicMock()
sys.modules['pyroaring'] = MagicMock()

# Set test environment variables
os.environ.setdefault('SECRET_KEY', 'test-secret-key-for-testing-only-not-production')
os.environ.setdefault('SUPABASE_URL', 'https://test.supabase.co')
os.environ.setdefault('SUPABASE_KEY', 'test-anon-key')
os.environ.setdefault('SUPABASE_SERVICE_KEY', 'test-service-key')
os.environ.setdefault('ENVIRONMENT', 'development')  # Must match pattern
os.environ.setdefault('DEBUG', 'false')

import pytest
from fastapi.testclient import TestClient

# Now import app after environment setup
from app.main import app
from app.core.config import settings


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def mock_supabase():
    """Mock Supabase client for testing."""
    with patch('app.db.supabase.get_supabase_client') as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client


@pytest.fixture
def mock_admin_supabase():
    """Mock Supabase admin client for testing."""
    with patch('app.db.supabase.get_supabase_admin_client') as mock:
        mock_client = MagicMock()
        mock.return_value = mock_client
        yield mock_client


@pytest.fixture
def sample_app_data():
    """Sample app data for testing."""
    return {
        'id': '123e4567-e89b-12d3-a456-426614174000',
        'name': 'Test App',
        'slug': 'test-app',
        'short_description': 'A test app',
        'full_description': 'Full description of the test app',
        'icon_url': 'https://example.com/icon.png',
        'developer_name': 'Test Developer',
        'developer_email': 'test@example.com',
        'website_url': 'https://example.com',
        'category_id': 'category-123',
        'is_published': True,
        'version': '1.0.0',
        'average_rating': 4.5,
        'review_count': 10,
        'install_count': 100,
        'created_at': '2024-01-01T00:00:00Z',
        'updated_at': '2024-01-01T00:00:00Z',
    }


@pytest.fixture
def sample_category_data():
    """Sample category data for testing."""
    return {
        'id': 'category-123',
        'name': 'Test Category',
        'slug': 'test-category',
        'description': 'A test category',
        'icon': 'test-icon',
        'sort_order': 1,
        'created_at': '2024-01-01T00:00:00Z',
    }


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset cache before each test."""
    from app.core.cache import get_cache
    cache = get_cache()
    # Use asyncio to run the async flush
    import asyncio
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # If loop is running (e.g., in async test), create a new loop
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        loop.run_until_complete(cache.flush())
    except Exception:
        pass  # Cache might not be initialized
    yield
    try:
        loop = asyncio.get_event_loop()
        if not loop.is_running():
            loop.run_until_complete(cache.flush())
    except Exception:
        pass
