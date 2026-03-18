"""Unit tests for install API endpoints."""
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi.testclient import TestClient

from app.main import app


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_install_service():
    """Create mock install service."""
    with patch("app.api.install.get_install_service") as mock:
        yield mock


@pytest.fixture
def mock_limiter():
    """Create mock rate limiter."""
    with patch("app.api.install.limiter") as mock:
        yield mock


@pytest.mark.asyncio
async def test_install_app_success(client, mock_install_service, mock_limiter):
    """Test successful app installation."""
    app_slug = "test-app"
    user_id = "test-user"

    # Mock service response
    mock_service = AsyncMock()
    mock_service.create_install.return_value = {
        "success": True,
        "app_slug": app_slug,
        "install_id": "install-123",
        "installed_at": "2026-03-18T04:00:00Z",
        "message": "App installed successfully",
    }

    mock_install_service.return_value = mock_service

    # Make request
    response = client.post(f"/marketplace/apps/{app_slug}/install")

    # Verify
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["app_slug"] == app_slug
    assert "install_id" in data
    assert "installed_at" in data

    # Verify service was called
    mock_service.create_install.assert_called_once_with(app_slug)


@pytest.mark.asyncio
async def test_install_app_already_installed(client, mock_install_service):
    """Test installation when app is already installed."""
    app_slug = "test-app"

    # Mock service raises ValueError
    mock_service = AsyncMock()
    mock_service.create_install.side_effect = ValueError("App already installed")

    mock_install_service.return_value = mock_service

    # Make request
    response = client.post(f"/marketplace/apps/{app_slug}/install")

    # Verify
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_install_app_not_found(client, mock_install_service):
    """Test installation when app doesn't exist."""
    app_slug = "non-existent-app"

    # Mock service raises ValueError
    mock_service = AsyncMock()
    mock_service.create_install.side_effect = ValueError("App not found")

    mock_install_service.return_value = mock_service

    # Make request
    response = client.post(f"/marketplace/apps/{app_slug}/install")

    # Verify
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_uninstall_app_success(client, mock_install_service, mock_limiter):
    """Test successful app uninstallation."""
    app_slug = "test-app"

    # Mock service response
    mock_service = AsyncMock()
    mock_service.remove_install.return_value = {
        "success": True,
        "app_slug": app_slug,
        "uninstalled_at": "2026-03-18T04:00:00Z",
        "message": "App uninstalled successfully",
    }

    mock_install_service.return_value = mock_service

    # Make request
    response = client.delete(f"/marketplace/apps/{app_slug}/install")

    # Verify
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["app_slug"] == app_slug
    assert "uninstalled_at" in data

    # Verify service was called
    mock_service.remove_install.assert_called_once_with(app_slug)


@pytest.mark.asyncio
async def test_uninstall_app_not_installed(client, mock_install_service):
    """Test uninstallation when app is not installed."""
    app_slug = "test-app"

    # Mock service raises ValueError
    mock_service = AsyncMock()
    mock_service.remove_install.side_effect = ValueError("App not installed")

    mock_install_service.return_value = mock_service

    # Make request
    response = client.delete(f"/marketplace/apps/{app_slug}/install")

    # Verify
    assert response.status_code == 404
    data = response.json()
    assert "detail" in data


@pytest.mark.asyncio
async def test_get_my_installs_success(client, mock_install_service, mock_limiter):
    """Test getting user's installed apps."""
    # Mock service response
    mock_service = AsyncMock()
    mock_service.get_my_installs.return_value = {
        "success": True,
        "apps": [
            {
                "slug": "app-1",
                "app_name": "App 1",
                "installed_at": "2026-03-18T04:00:00Z",
            },
            {
                "slug": "app-2",
                "app_name": "App 2",
                "installed_at": "2026-03-17T10:00:00Z",
            },
        ],
    }

    mock_install_service.return_value = mock_service

    # Make request
    response = client.get("/marketplace/my-installs")

    # Verify
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert len(data["apps"]) == 2
    assert data["apps"][0]["slug"] == "app-1"
    assert data["apps"][1]["slug"] == "app-2"

    # Verify service was called
    mock_service.get_my_installs.assert_called_once()


@pytest.mark.asyncio
async def test_get_install_status_installed(client, mock_install_service, mock_limiter):
    """Test checking install status when app is installed."""
    app_slug = "test-app"

    # Mock service response
    mock_service = AsyncMock()
    mock_service.get_install_status.return_value = {
        "success": True,
        "app_slug": app_slug,
        "is_installed": True,
        "installed_at": "2026-03-18T04:00:00Z",
    }

    mock_install_service.return_value = mock_service

    # Make request
    response = client.get(f"/marketplace/apps/{app_slug}/install-status")

    # Verify
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["app_slug"] == app_slug
    assert data["is_installed"] is True
    assert data["installed_at"] is not None

    # Verify service was called
    mock_service.get_install_status.assert_called_once_with(app_slug)


@pytest.mark.asyncio
async def test_get_install_status_not_installed(client, mock_install_service, mock_limiter):
    """Test checking install status when app is not installed."""
    app_slug = "test-app"

    # Mock service response
    mock_service = AsyncMock()
    mock_service.get_install_status.return_value = {
        "success": True,
        "app_slug": app_slug,
        "is_installed": False,
    }

    mock_install_service.return_value = mock_service

    # Make request
    response = client.get(f"/marketplace/apps/{app_slug}/install-status")

    # Verify
    assert response.status_code == 200
    data = response.json()
    assert data["success"] is True
    assert data["app_slug"] == app_slug
    assert data["is_installed"] is False

    # Verify service was called
    mock_service.get_install_status.assert_called_once_with(app_slug)


@pytest.mark.asyncio
async def test_install_rate_limited(client, mock_install_service, mock_limiter):
    """Test rate limiting on install endpoint."""
    # Mock rate limiter raises RateLimitExceeded
    from slowapi.errors import RateLimitExceeded

    mock_limiter.limit.side_effect = RateLimitExceeded()

    # Make request
    response = client.post("/marketplace/apps/test-app/install")

    # Verify
    assert response.status_code == 429
    data = response.json()
    assert "detail" in data


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
