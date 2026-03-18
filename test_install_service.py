"""Unit tests for InstallService."""
import asyncio
import pytest
from datetime import datetime, timezone
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.install_service import InstallService
from app.models.install import UserInstall
from app.models.app import App
from app.schemas.install import InstallResponse, UninstallResponse, MyInstallsResponse, InstallStatusResponse


@pytest.fixture
def mock_db():
    """Create a mock database session."""
    db = AsyncMock(spec=AsyncSession)
    return db


@pytest.fixture
def install_service(mock_db):
    """Create InstallService instance with mock DB."""
    return InstallService(db=mock_db)


@pytest.mark.asyncio
async def test_create_install_success(install_service, mock_db):
    """Test successful app installation."""
    app_slug = "test-app"
    user_id = "user-123"

    # Mock app retrieval
    mock_app = MagicMock(spec=App)
    mock_app.slug = app_slug
    mock_app.install_count = 0
    mock_app_result = MagicMock()
    mock_app_result.scalar_one_or_none.return_value = mock_app

    # Mock existing install check (none)
    mock_existing_result = MagicMock()
    mock_existing_result.scalar_one_or_none.return_value = None

    # Mock new install creation
    mock_new_install = MagicMock(spec=UserInstall)
    mock_new_install.id = "install-123"
    mock_new_install.installed_at = datetime.now(timezone.utc)
    mock_new_install.user_id = user_id
    mock_new_install.app_slug = app_slug
    mock_install_result = MagicMock()
    mock_install_result.scalar_one_or_none.return_value = None
    mock_install_result.scalar.return_value = None

    # Mock fresh install creation
    mock_inserted_install = MagicMock()
    mock_inserted_install.id = "install-456"
    mock_inserted_install.user_id = user_id
    mock_inserted_install.app_slug = app_slug
    mock_inserted_install.installed_at = datetime.now(timezone.utc)
    mock_inserted_inst_result = MagicMock()
    mock_inserted_inst_result.scalar_one_or_none.return_value = mock_inserted_install

    # Configure DB query chain
    mock_db.execute.side_effect = [
        mock_app_result,  # Get app
        mock_existing_result,  # Check existing install
        mock_install_result,  # Fresh install check
        mock_inserted_inst_result,  # Insert install
    ]

    # Execute
    result = await install_service.create_install(app_slug)

    # Verify
    assert isinstance(result, InstallResponse)
    assert result.app_slug == app_slug
    assert result.install_id == "install-456"
    assert "installed" in result.message.lower()

    # Verify app install_count was incremented
    assert mock_app.install_count == 1

    # Verify commit was called
    mock_db.commit.assert_called_once()
    mock_db.refresh.assert_called()


@pytest.mark.asyncio
async def test_create_install_already_installed(install_service, mock_db):
    """Test installation when app is already installed."""
    app_slug = "test-app"
    user_id = "user-123"

    # Mock app retrieval
    mock_app = MagicMock(spec=App)
    mock_app.slug = app_slug
    mock_app.install_count = 5
    mock_app_result = MagicMock()
    mock_app_result.scalar_one_or_none.return_value = mock_app

    # Mock existing install check (already installed)
    mock_existing = MagicMock(spec=UserInstall)
    mock_existing_result = MagicMock()
    mock_existing_result.scalar_one_or_none.return_value = mock_existing

    # Configure DB
    mock_db.execute.side_effect = [
        mock_app_result,  # Get app
        mock_existing_result,  # Check existing install
    ]

    # Execute
    with pytest.raises(ValueError, match="already installed"):
        await install_service.create_install(app_slug)


@pytest.mark.asyncio
async def test_create_install_app_not_found(install_service, mock_db):
    """Test installation when app doesn't exist."""
    app_slug = "non-existent-app"

    # Mock app retrieval (not found)
    mock_app_result = MagicMock()
    mock_app_result.scalar_one_or_none.return_value = None

    mock_db.execute.return_value = mock_app_result

    # Execute
    with pytest.raises(ValueError, match="not found"):
        await install_service.create_install(app_slug)


@pytest.mark.asyncio
async def test_remove_install_success(install_service, mock_db):
    """Test successful app uninstallation."""
    app_slug = "test-app"
    user_id = "user-123"

    # Mock install retrieval
    mock_install = MagicMock(spec=UserInstall)
    mock_install.id = "install-123"
    mock_install.installed_at = datetime.now(timezone.utc)
    mock_install_result = MagicMock()
    mock_install_result.scalar_one_or_none.return_value = mock_install

    # Mock app retrieval
    mock_app = MagicMock(spec=App)
    mock_app.slug = app_slug
    mock_app.install_count = 10
    mock_app_result = MagicMock()
    mock_app_result.scalar_one_or_none.return_value = mock_app

    # Configure DB
    mock_db.execute.side_effect = [
        mock_install_result,  # Get install
        mock_app_result,  # Get app
    ]

    # Execute
    result = await install_service.remove_install(app_slug)

    # Verify
    assert isinstance(result, UninstallResponse)
    assert result.app_slug == app_slug
    assert "uninstalled" in result.message.lower()

    # Verify app install_count was decremented
    assert mock_app.install_count == 9

    # Verify commit and delete were called
    mock_db.commit.assert_called_once()
    mock_db.delete.assert_called_once_with(mock_install)


@pytest.mark.asyncio
async def test_remove_install_not_installed(install_service, mock_db):
    """Test uninstallation when app is not installed."""
    app_slug = "test-app"

    # Mock install retrieval (not installed)
    mock_install_result = MagicMock()
    mock_install_result.scalar_one_or_none.return_value = None

    mock_db.execute.return_value = mock_install_result

    # Execute
    with pytest.raises(ValueError, match="not installed"):
        await install_service.remove_install(app_slug)


@pytest.mark.asyncio
async def test_get_my_installs_empty(install_service, mock_db):
    """Test getting user's installed apps when none exist."""
    user_id = "user-123"

    # Mock install query (no results)
    mock_result = MagicMock()
    mock_result.scalars.return_value.all.return_value = []

    mock_db.execute.return_value = mock_result

    # Execute
    result = await install_service.get_my_installs()

    # Verify
    assert isinstance(result, MyInstallsResponse)
    assert result.apps == []
    assert result.success is True


@pytest.mark.asyncio
async def test_get_my_installs_with_apps(install_service, mock_db):
    """Test getting user's installed apps with results."""
    user_id = "user-123"

    # Mock install records
    mock_install1 = MagicMock()
    mock_install1.app_slug = "app-1"
    mock_install1.installed_at = datetime.now(timezone.utc)

    mock_install2 = MagicMock()
    mock_install2.app_slug = "app-2"
    mock_install2.installed_at = datetime.now(timezone.utc)

    mock_installs = [mock_install1, mock_install2]

    # Mock install query
    mock_install_result = MagicMock()
    mock_install_result.scalars.return_value.all.return_value = mock_installs

    # Mock app retrieval
    mock_app1 = MagicMock()
    mock_app1.slug = "app-1"
    mock_app1.name = "App 1"

    mock_app2 = MagicMock()
    mock_app2.slug = "app-2"
    mock_app2.name = "App 2"

    mock_apps = [mock_app1, mock_app2]

    mock_app_result = MagicMock()
    mock_app_result.scalars.return_value.all.return_value = mock_apps

    # Configure DB
    mock_db.execute.side_effect = [
        mock_install_result,  # Get installs
        mock_app_result,  # Get apps
    ]

    # Execute
    result = await install_service.get_my_installs()

    # Verify
    assert isinstance(result, MyInstallsResponse)
    assert len(result.apps) == 2
    assert result.apps[0].slug == "app-1"
    assert result.apps[0].app_name == "App 1"
    assert result.apps[1].slug == "app-2"
    assert result.apps[1].app_name == "App 2"


@pytest.mark.asyncio
async def test_get_install_status_installed(install_service, mock_db):
    """Test checking install status when app is installed."""
    app_slug = "test-app"
    user_id = "user-123"

    # Mock existing install
    mock_install = MagicMock(spec=UserInstall)
    mock_install.installed_at = datetime.now(timezone.utc)
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = mock_install

    mock_db.execute.return_value = mock_result

    # Execute
    result = await install_service.get_install_status(app_slug)

    # Verify
    assert isinstance(result, InstallStatusResponse)
    assert result.app_slug == app_slug
    assert result.is_installed is True
    assert result.installed_at is not None


@pytest.mark.asyncio
async def test_get_install_status_not_installed(install_service, mock_db):
    """Test checking install status when app is not installed."""
    app_slug = "test-app"

    # Mock no existing install
    mock_result = MagicMock()
    mock_result.scalar_one_or_none.return_value = None

    mock_db.execute.return_value = mock_result

    # Execute
    result = await install_service.get_install_status(app_slug)

    # Verify
    assert isinstance(result, InstallStatusResponse)
    assert result.app_slug == app_slug
    assert result.is_installed is False
    assert result.installed_at is None


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
