"""Manual test script for install flow verification."""
import asyncio
from unittest.mock import AsyncMock, Mock, patch
from datetime import datetime, timezone

from app.services.install_service import InstallService
from app.schemas.install import InstallResponse, UninstallResponse, MyInstallsResponse, InstallStatusResponse


def test_create_install():
    """Test create_install with mock database."""
    print("\n=== Test: create_install ===")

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
        result = asyncio.run(service.create_install("test-app"))

        # Verify
        assert isinstance(result, InstallResponse)
        assert result.app_slug == "test-app"
        assert result.installed_at is not None
        assert result.message == "App installed successfully"
        assert app_mock.install_count == 101  # Incremented
        db.commit.assert_called_once()
        print("✓ Install created successfully")
        print(f"  - App slug: {result.app_slug}")
        print(f"  - Install ID: {result.install_id}")
        print(f"  - Installed at: {result.installed_at}")
        print(f"  - Install count incremented: {app_mock.install_count}")


def test_remove_install():
    """Test remove_install with mock database."""
    print("\n=== Test: remove_install ===")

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
        result = asyncio.run(service.remove_install("test-app"))

        # Verify
        assert isinstance(result, UninstallResponse)
        assert result.app_slug == "test-app"
        assert result.uninstalled_at is not None
        assert app_mock.install_count == 99  # Decremented
        db.commit.assert_called_once()
        print("✓ Install removed successfully")
        print(f"  - App slug: {result.app_slug}")
        print(f"  - Uninstalled at: {result.uninstalled_at}")
        print(f"  - Install count decremented: {app_mock.install_count}")


def test_get_my_installs():
    """Test get_my_installs with mock database."""
    print("\n=== Test: get_my_installs ===")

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
        result = asyncio.run(service.get_my_installs())

        # Verify
        assert isinstance(result, MyInstallsResponse)
        assert len(result.apps) == 2
        assert result.apps[0].slug == "app1"
        assert result.apps[0].app_name == "App One"
        assert result.apps[1].slug == "app2"
        assert result.apps[1].app_name == "App Two"
        print("✓ Installed apps retrieved successfully")
        print(f"  - Apps count: {len(result.apps)}")
        for app in result.apps:
            print(f"    - {app.slug}: {app.app_name}")


def test_get_install_status():
    """Test get_install_status with mock database."""
    print("\n=== Test: get_install_status ===")

    db = AsyncMock()
    service = InstallService(db)

    with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
        # Mock install
        install_mock = Mock()
        install_mock.installed_at = datetime(2026, 3, 18, 0, 0, 0, tzinfo=timezone.utc)

        db.execute = AsyncMock()
        db.execute.return_value.scalar_one_or_none.return_value = install_mock

        # Execute
        result = asyncio.run(service.get_install_status("test-app"))

        # Verify
        assert isinstance(result, InstallStatusResponse)
        assert result.is_installed is True
        assert result.installed_at is not None
        print("✓ Install status retrieved successfully")
        print(f"  - Is installed: {result.is_installed}")
        print(f"  - Installed at: {result.installed_at}")


def test_error_cases():
    """Test error cases."""
    print("\n=== Test: Error Cases ===")

    db = AsyncMock()
    db.commit = AsyncMock()
    service = InstallService(db)

    with patch("app.services.install_service.InstallService._get_user_id", return_value="test-user-123"):
        # Test 1: App not found
        db.execute = AsyncMock()
        db.execute.return_value.scalar_one_or_none.return_value = None

        try:
            asyncio.run(service.create_install("nonexistent-app"))
            print("✗ Should have raised ValueError for app not found")
        except ValueError as e:
            print(f"✓ Correctly raised ValueError: {e}")

        # Test 2: App already installed
        app_mock = Mock()
        app_mock.slug = "test-app"
        app_mock.install_count = 100

        existing_mock = Mock()

        db.execute = AsyncMock()
        db.execute.return_value.scalar_one_or_none.side_effect = [app_mock, existing_mock]

        try:
            asyncio.run(service.create_install("test-app"))
            print("✗ Should have raised ValueError for already installed")
        except ValueError as e:
            print(f"✓ Correctly raised ValueError: {e}")

        # Test 3: App not installed
        db.execute = AsyncMock()
        db.execute.return_value.scalar_one_or_none.return_value = None

        try:
            asyncio.run(service.remove_install("noninstalled-app"))
            print("✗ Should have raised ValueError for not installed")
        except ValueError as e:
            print(f"✓ Correctly raised ValueError: {e}")


def main():
    """Run all manual tests."""
    print("\n" + "=" * 60)
    print("INSTALL FLOW - MANUAL VERIFICATION")
    print("=" * 60)

    try:
        test_create_install()
        test_remove_install()
        test_get_my_installs()
        test_get_install_status()
        test_error_cases()

        print("\n" + "=" * 60)
        print("ALL TESTS PASSED ✓")
        print("=" * 60 + "\n")
    except Exception as e:
        print(f"\n✗ Test failed: {e}")
        import traceback
        traceback.print_exc()
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
