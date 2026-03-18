"""Unit tests for install flow."""
from datetime import datetime, timezone
import pytest
from unittest.mock import AsyncMock, MagicMock, patch

from sqlalchemy.ext.asyncio import AsyncSession

from app.services.install_service import InstallService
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
    user_id = "test-user"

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

    # Configure DB query chain
    mock_db.execute.side_effect = [
        mock_app_result,  # Get app
        mock_existing_result,  # Check existing install
        mock_install_result,  # Fresh install check
        mock_new_install,  # Return the same mock for the insert
    ]

    # Execute
    result = await install_service.create_install(app_slug)

    # Verify
    assert isinstance(result, InstallResponse)
    assert result.app_slug == app_slug
    assert result.install_id == "install-123"
    assert "installed" in result.message.lower()

    # Verify app install_count was incremented
    assert mock_app.install_count == 1

    # Verify commit was called
    mock_db.commit.assert_called_once()


@pytest.mark.asyncio
async def test_create_install_already_installed(install_service, mock_db):
    """Test installation when app is already installed."""
    app_slug = "test-app"
    user_id = "test-user"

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
async def test_remove_install_success(install_service, mock_db):
    """Test successful app uninstallation."""
    app_slug = "test-app"
    user_id = "test-user"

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
async def test_get_my_installs_empty(install_service, mock_db):
    """Test getting user's installed apps when none exist."""
    user_id = "test-user"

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
async def test_get_install_status_installed(install_service, mock_db):
    """Test checking install status when app is installed."""
    app_slug = "test-app"
    user_id = "test-user"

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


# Mock models for imports
class App:
    slug: str
    install_count: int

class UserInstall:
    id: str
    user_id: str
    app_slug: str
    installed_at: str

if __name__ == "__main__":
    pytest.main([__file__, "-v"])
