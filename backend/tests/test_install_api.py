"""Tests for install API endpoints."""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from fastapi.testclient import TestClient

from app.main import app


class TestInstallEndpoint:
    """Tests for install API endpoints."""

    @patch("app.api.install.get_install_service")
    def test_install_app_success(self, mock_get_service, client):
        """Should install app successfully."""
        from app.schemas.install import InstallResponse

        mock_service = AsyncMock()
        mock_service.create_install.return_value = InstallResponse(
            app_slug="test-app",
            install_id="test-install-id",
            installed_at="2026-03-18T00:00:00Z",
            message="App installed successfully"
        )
        mock_get_service.return_value = mock_service

        response = client.post("/api/marketplace/apps/test-app/install")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["app_slug"] == "test-app"
        assert data["install_id"] == "test-install-id"
        assert data["installed_at"] == "2026-03-18T00:00:00Z"

    @patch("app.api.install.get_install_service")
    def test_install_app_not_found(self, mock_get_service, client):
        """Should return 404 if app not found."""
        mock_service = AsyncMock()
        mock_service.create_install.side_effect = ValueError("App not found: test-app")
        mock_get_service.return_value = mock_service

        response = client.post("/marketplace/apps/test-app/install")

        assert response.status_code == 404
        assert "not found" in response.json()["detail"].lower()

    @patch("app.api.install.get_install_service")
    def test_install_app_already_installed(self, mock_get_service, client):
        """Should return 400 if app already installed."""
        mock_service = AsyncMock()
        mock_service.create_install.side_effect = ValueError("App already installed: test-app")
        mock_get_service.return_value = mock_service

        response = client.post("/marketplace/apps/test-app/install")

        assert response.status_code == 400

    @patch("app.api.install.get_install_service")
    def test_uninstall_app_success(self, mock_get_service, client):
        """Should uninstall app successfully."""
        from app.schemas.install import UninstallResponse

        mock_service = AsyncMock()
        mock_service.remove_install.return_value = UninstallResponse(
            app_slug="test-app",
            uninstalled_at="2026-03-18T00:00:00Z",
            message="App uninstalled successfully"
        )
        mock_get_service.return_value = mock_service

        response = client.delete("/marketplace/apps/test-app/install")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["app_slug"] == "test-app"

    @patch("app.api.install.get_install_service")
    def test_uninstall_app_not_installed(self, mock_get_service, client):
        """Should return 400 if app not installed."""
        mock_service = AsyncMock()
        mock_service.remove_install.side_effect = ValueError("App not installed: test-app")
        mock_get_service.return_value = mock_service

        response = client.delete("/marketplace/apps/test-app/install")

        assert response.status_code == 400

    @patch("app.api.install.get_install_service")
    def test_get_my_installs_success(self, mock_get_service, client):
        """Should return user's installed apps."""
        from app.schemas.install import MyInstallsResponse

        mock_service = AsyncMock()
        mock_service.get_my_installs.return_value = MyInstallsResponse(
            apps=[
                {
                    "slug": "app1",
                    "app_name": "App One",
                    "installed_at": "2026-03-18T00:00:00Z"
                },
                {
                    "slug": "app2",
                    "app_name": "App Two",
                    "installed_at": "2026-03-17T12:00:00Z"
                }
            ]
        )
        mock_get_service.return_value = mock_service

        response = client.get("/marketplace/my-installs")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert len(data["apps"]) == 2

    @patch("app.api.install.get_install_service")
    def test_get_install_status_installed(self, mock_get_service, client):
        """Should return true if app installed."""
        from app.schemas.install import InstallStatusResponse

        mock_service = AsyncMock()
        mock_service.get_install_status.return_value = InstallStatusResponse(
            app_slug="test-app",
            is_installed=True,
            installed_at="2026-03-18T00:00:00Z"
        )
        mock_get_service.return_value = mock_service

        response = client.get("/api/marketplace/apps/test-app/install-status")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["is_installed"] is True

    @patch("app.api.install.get_install_service")
    def test_get_install_status_not_installed(self, mock_get_service, client):
        """Should return false if app not installed."""
        from app.schemas.install import InstallStatusResponse

        mock_service = AsyncMock()
        mock_service.get_install_status.return_value = InstallStatusResponse(
            app_slug="test-app",
            is_installed=False
        )
        mock_get_service.return_value = mock_service

        response = client.get("/api/marketplace/apps/test-app/install-status")

        assert response.status_code == 200
        data = response.json()
        assert data["success"] is True
        assert data["is_installed"] is False
