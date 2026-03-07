"""Pytest configuration and fixtures."""
import os
import sys
from unittest.mock import MagicMock, patch, Mock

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
import asyncio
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
def sample_app():
    """Sample app for testing (used by service tests)."""
    return {
        'id': '123e4567-e89b-12d3-a456-426614174000',
        'name': 'Test App',
        'slug': 'test-app',
        'short_description': 'A test app for testing',
        'description': 'Full description of the test app',
        'developer_name': 'Test Developer',
        'category_id': 'category-123',
        'logo_url': 'https://example.com/icon.png',
        'website_url': 'https://example.com',
        'average_rating': 4.5,
        'review_count': 10,
        'install_count': 100,
        'pricing_type': 'free',
        'is_published': True,
        'status': 'approved',
        'created_at': '2024-01-01T00:00:00Z',
        'updated_at': '2024-01-01T00:00:00Z',
    }


@pytest.fixture
def sample_apps_list():
    """Sample list of apps for testing."""
    return [
        {
            'id': '123e4567-e89b-12d3-a456-426614174000',
            'name': 'Kumpulan',
            'slug': 'kumpulan',
            'short_description': 'Group buying for enterprise procurement',
            'description': '# Kumpulan',
            'developer_name': 'SourceSage',
            'category_id': 'category-1',
            'logo_url': 'https://example.com/icon.png',
            'average_rating': 4.5,
            'review_count': 128,
            'install_count': 1024,
            'pricing_type': 'free',
            'is_published': True,
            'status': 'approved',
            'is_featured': True,
            'created_at': '2024-01-01T00:00:00Z',
            'updated_at': '2024-01-01T00:00:00Z',
        },
        {
            'id': '223e4567-e89b-12d3-a456-426614174001',
            'name': 'ProcureAnalytics',
            'slug': 'procure-analytics',
            'short_description': 'AI-powered procurement analytics',
            'description': '# ProcureAnalytics',
            'developer_name': 'SourceSage',
            'category_id': 'category-2',
            'logo_url': 'https://example.com/icon2.png',
            'average_rating': 4.8,
            'review_count': 64,
            'install_count': 512,
            'pricing_type': 'paid',
            'is_published': True,
            'status': 'approved',
            'is_featured': False,
            'created_at': '2024-01-02T00:00:00Z',
            'updated_at': '2024-01-02T00:00:00Z',
        },
    ]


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


def _run_async(coro):
    """Run an async coroutine in a safe way."""
    try:
        loop = asyncio.get_event_loop()
        if loop.is_running():
            # Create a new loop if current one is running
            new_loop = asyncio.new_event_loop()
            asyncio.set_event_loop(new_loop)
            try:
                return new_loop.run_until_complete(coro)
            finally:
                new_loop.close()
                asyncio.set_event_loop(loop)
        else:
            return loop.run_until_complete(coro)
    except RuntimeError:
        # No loop running, create one
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            loop.close()


@pytest.fixture(autouse=True)
def reset_cache():
    """Reset cache before and after each test."""
    from app.core.cache import _cache_instance, MemoryCacheBackend
    
    # Reset the global cache instance to a fresh memory cache
    import app.core.cache as cache_module
    cache_module._cache_instance = MemoryCacheBackend(maxsize=1000, default_ttl=300)
    
    yield
    
    # Reset again after test
    cache_module._cache_instance = MemoryCacheBackend(maxsize=1000, default_ttl=300)
