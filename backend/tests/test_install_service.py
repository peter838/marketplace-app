"""Tests for install service."""
import pytest
from unittest.mock import Mock, AsyncMock, patch
from datetime import datetime, timezone

from app.services.install_service import InstallService
from app.schemas.install import InstallResponse, UninstallResponse, MyInstallsResponse, InstallStatusResponse


class TestCreateInstall:
    """Tests for create_install method."""

    @pytest.mark.asyncio
    async def test_create_install_success(self):
        """Should create install record and increment count."""
        db = AsyncMock()
        db.commit = AsyncMock()
        db.refresh = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock app
            app_mock = Mock()
            app_mock.slug = "test-app"
            app_mock.install_count = 100

            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.return_value = app_mock

            # Mock existing install check
            existing_mock = Mock()
            db.execute.return_value.scalar_one_or_none.return_value = None

            # Execute
            result = await service.create_install("test-app")

            # Verify
            assert isinstance(result, InstallResponse)
            assert result.app_slug == "test-app"
            assert result.installed_at is not None
            assert result.message == "App installed successfully"
            assert app_mock.install_count == 101  # Incremented
            db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_create_install_not_found(self):
        """Should raise ValueError if app not found."""
        db = AsyncMock()
        db.commit = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.return_value = None  # No app

            with pytest.raises(ValueError, match="App not found"):
                await service.create_install("nonexistent-app")

            db.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_create_install_already_installed(self):
        """Should raise ValueError if app already installed."""
        db = AsyncMock()
        db.commit = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock app
            app_mock = Mock()
            app_mock.slug = "test-app"
            app_mock.install_count = 100

            # Mock existing install
            existing_mock = Mock()

            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.side_effect = [app_mock, existing_mock]

            with pytest.raises(ValueError, match="App already installed"):
                await service.create_install("test-app")

            db.commit.assert_not_called()


class TestRemoveInstall:
    """Tests for remove_install method."""

    @pytest.mark.asyncio
    async def test_remove_install_success(self):
        """Should delete install record and decrement count."""
        db = AsyncMock()
        db.commit = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock install record
            install_mock = Mock()
            install_mock.app_slug = "test-app"

            # Mock app
            app_mock = Mock()
            app_mock.slug = "test-app"
            app_mock.install_count = 100

            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.side_effect = [install_mock, app_mock]

            # Execute
            result = await service.remove_install("test-app")

            # Verify
            assert isinstance(result, UninstallResponse)
            assert result.app_slug == "test-app"
            assert result.uninstalled_at is not None
            assert app_mock.install_count == 99  # Decremented
            db.commit.assert_called_once()

    @pytest.mark.asyncio
    async def test_remove_install_not_installed(self):
        """Should raise ValueError if app not installed."""
        db = AsyncMock()
        db.commit = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.return_value = None  # No install

            with pytest.raises(ValueError, match="App not installed"):
                await service.remove_install("noninstalled-app")

            db.commit.assert_not_called()

    @pytest.mark.asyncio
    async def test_remove_install_app_not_found(self):
        """Should raise ValueError if app not found."""
        db = AsyncMock()
        db.commit = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock install record
            install_mock = Mock()
            install_mock.app_slug = "test-app"

            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.side_effect = [install_mock, None]  # No app

            with pytest.raises(ValueError, match="App not found"):
                await service.remove_install("test-app")

            db.commit.assert_not_called()


class TestGetMyInstalls:
    """Tests for get_my_installs method."""

    @pytest.mark.asyncio
    async def test_get_my_installs_with_apps(self):
        """Should return list of installed apps with details."""
        db = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock install records
            install1 = Mock()
            install1.app_slug = "app1"
            install1.installed_at = datetime(2026, 3, 18, 0, 0, 0, tzinfo=timezone.utc)

            install2 = Mock()
            install2.app_slug = "app2"
            install2.installed_at = datetime(2026, 3, 17, 12, 0, 0, tzinfo=timezone.utc)

            # Mock apps
            app1 = Mock()
            app1.slug = "app1"
            app1.name = "App One"

            app2 = Mock()
            app2.slug = "app2"
            app2.name = "App Two"

            db.execute = AsyncMock()
            db.execute.return_value.scalars.return_value.all.return_value = [install1, install2]
            db.execute.return_value.execute.return_value.scalars.return_value.all.return_value = [app1, app2]

            # Execute
            result = await service.get_my_installs()

            # Verify
            assert isinstance(result, MyInstallsResponse)
            assert len(result.apps) == 2
            assert result.apps[0].slug == "app1"
            assert result.apps[0].app_name == "App One"
            assert result.apps[1].slug == "app2"
            assert result.apps[1].app_name == "App Two"

    @pytest.mark.asyncio
    async def test_get_my_installs_no_apps(self):
        """Should return empty list when no apps installed."""
        db = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            db.execute = AsyncMock()
            db.execute.return_value.scalars.return_value.all.return_value = []

            # Execute
            result = await service.get_my_installs()

            # Verify
            assert isinstance(result, MyInstallsResponse)
            assert len(result.apps) == 0


class TestGetInstallStatus:
    """Tests for get_install_status method."""

    @pytest.mark.asyncio
    async def test_get_install_status_installed(self):
        """Should return true if app is installed."""
        db = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            # Mock install
            install_mock = Mock()
            install_mock.installed_at = datetime(2026, 3, 18, 0, 0, 0, tzinfo=timezone.utc)

            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.return_value = install_mock

            # Execute
            result = await service.get_install_status("test-app")

            # Verify
            assert isinstance(result, InstallStatusResponse)
            assert result.is_installed is True
            assert result.installed_at is not None

    @pytest.mark.asyncio
    async def test_get_install_status_not_installed(self):
        """Should return false if app not installed."""
        db = AsyncMock()
        service = InstallService(db)

        with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
            db.execute = AsyncMock()
            db.execute.return_value.scalar_one_or_none.return_value = None

            # Execute
            result = await service.get_install_status("test-app")

            # Verify
            assert isinstance(result, InstallStatusResponse)
            assert result.is_installed is False
            assert result.installed_at is None
