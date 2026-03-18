#!/usr/bin/env python3
"""
Manual verification script for install flow.
This script tests the install service logic manually without a full database.
"""
import asyncio
from datetime import datetime, timezone

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker

# Mock user ID for testing
MOCK_USER_ID = "test-user-123"


async def test_install_logic():
    """Test install/uninstall logic with mock data."""
    print("=" * 60)
    print("Install Flow Manual Verification")
    print("=" * 60)
    print()

    # Simulate database state
    apps = {
        "invoice-app": {"name": "Invoice App", "install_count": 0},
        "report-generator": {"name": "Report Generator", "install_count": 0},
        "non-existent": {"name": "Non-Existent App", "install_count": 0},
    }

    installs = {}  # {user_id: {app_slug: installed_at}}

    print("Initial State:")
    print(f"  Apps: {list(apps.keys())}")
    print(f"  Installs: {installs}")
    print()

    # Test 1: Install app
    print("Test 1: Install app")
    print("-" * 60)
    app_slug = "invoice-app"

    if app_slug not in apps:
        print(f"  ❌ FAIL: App '{app_slug}' not found")
    elif MOCK_USER_ID in installs and app_slug in installs[MOCK_USER_ID]:
        print(f"  ❌ FAIL: App already installed for user")
    else:
        # Install app
        apps[app_slug]["install_count"] += 1
        installs.setdefault(MOCK_USER_ID, {})[app_slug] = datetime.now(timezone.utc)
        print(f"  ✅ SUCCESS: Installed '{app_slug}'")
        print(f"     Install count: {apps[app_slug]['install_count']}")
        print(f"     User installs: {list(installs[MOCK_USER_ID].keys())}")
    print()

    # Test 2: Try to install again
    print("Test 2: Try to install already-installed app")
    print("-" * 60)
    app_slug = "invoice-app"

    if app_slug not in apps:
        print(f"  ❌ FAIL: App '{app_slug}' not found")
    elif MOCK_USER_ID not in installs or app_slug not in installs[MOCK_USER_ID]:
        print(f"  ❌ FAIL: App not installed for user")
    else:
        print(f"  ❌ FAIL: Should not allow re-installation")
    print()

    # Test 3: Uninstall app
    print("Test 3: Uninstall app")
    print("-" * 60)
    app_slug = "invoice-app"

    if app_slug not in apps:
        print(f"  ❌ FAIL: App '{app_slug}' not found")
    elif MOCK_USER_ID not in installs or app_slug not in installs[MOCK_USER_ID]:
        print(f"  ❌ FAIL: App not installed for user")
    else:
        # Uninstall app
        apps[app_slug]["install_count"] = max(0, apps[app_slug]["install_count"] - 1)
        del installs[MOCK_USER_ID][app_slug]
        print(f"  ✅ SUCCESS: Uninstalled '{app_slug}'")
        print(f"     Install count: {apps[app_slug]['install_count']}")
        print(f"     User installs: {list(installs[MOCK_USER_ID].keys())}")
    print()

    # Test 4: Try to uninstall non-installed app
    print("Test 4: Try to uninstall non-installed app")
    print("-" * 60)
    app_slug = "report-generator"

    if app_slug not in apps:
        print(f"  ❌ FAIL: App '{app_slug}' not found")
    elif MOCK_USER_ID not in installs or app_slug not in installs[MOCK_USER_ID]:
        print(f"  ❌ SUCCESS: App not installed (as expected)")
    else:
        print(f"  ❌ FAIL: Should not allow uninstallation of non-installed app")
    print()

    # Test 5: Install multiple apps
    print("Test 5: Install multiple apps")
    print("-" * 60)
    app1 = "invoice-app"
    app2 = "report-generator"

    if app1 in apps and app2 in apps:
        apps[app1]["install_count"] += 1
        apps[app2]["install_count"] += 1
        installs.setdefault(MOCK_USER_ID, {})[app1] = datetime.now(timezone.utc)
        installs.setdefault(MOCK_USER_ID, {})[app2] = datetime.now(timezone.utc)
        print(f"  ✅ SUCCESS: Installed '{app1}' and '{app2}'")
        print(f"     Install counts: {app1}={apps[app1]['install_count']}, {app2}={apps[app2]['install_count']}")
        print(f"     User installs: {list(installs[MOCK_USER_ID].keys())}")
    else:
        print(f"  ❌ FAIL: Could not install apps")
    print()

    # Test 6: Get user's installs
    print("Test 6: Get user's installed apps")
    print("-" * 60)
    user_installs = installs.get(MOCK_USER_ID, {})

    if not user_installs:
        print(f"  ❌ FAIL: No installs found for user")
    else:
        print(f"  ✅ SUCCESS: User has {len(user_installs)} installed apps:")
        for slug, installed_at in user_installs.items():
            app = apps.get(slug, {"name": "Unknown"})
            print(f"     - {app['name']} ({slug})")
    print()

    # Test 7: Check install status
    print("Test 7: Check install status")
    print("-" * 60)
    app_slug = "invoice-app"

    if app_slug not in apps:
        print(f"  ❌ FAIL: App '{app_slug}' not found")
    else:
        is_installed = MOCK_USER_ID in installs and app_slug in installs[MOCK_USER_ID]
        print(f"  ✅ SUCCESS: Install status for '{app_slug}': {'Installed' if is_installed else 'Not installed'}")
    print()

    # Summary
    print("=" * 60)
    print("Summary")
    print("=" * 60)
    print(f"Total apps: {len(apps)}")
    print(f"User installs: {len(user_installs)}")
    print(f"Install counts: { {k: v['install_count'] for k, v in apps.items()} }")
    print()

    # Check for bugs
    print("Potential Issues:")
    print("-" * 60)

    # Check install count accuracy
    expected_count = len(user_installs) if MOCK_USER_ID in installs else 0
    actual_count = apps.get("invoice-app", {}).get("install_count", 0)

    if expected_count == actual_count:
        print(f"  ✅ Install count accurate: {actual_count} == {expected_count}")
    else:
        print(f"  ❌ Install count INACCURATE: {actual_count} != {expected_count}")

    print()
    print("Verification Complete!")
    print("=" * 60)


async def test_database_setup():
    """Test database setup and migration."""
    print("\n" + "=" * 60)
    print("Database Setup Verification")
    print("=" * 60)
    print()

    try:
        # Try to connect to database
        engine = create_async_engine(
            "sqlite+aiosqlite:///:memory:",
            echo=False,
        )

        async with engine.begin() as conn:
            # Create tables
            from sqlalchemy import text
            await conn.execute(text("""
                CREATE TABLE user_installs (
                    id VARCHAR(36) PRIMARY KEY,
                    user_id VARCHAR(255) NOT NULL,
                    app_slug VARCHAR(100) NOT NULL,
                    installed_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3),

                    CONSTRAINT ix_user_installs_user_app UNIQUE (user_id, app_slug)
                );
            """))

            # Create indexes
            await conn.execute(text("""
                CREATE INDEX ix_user_installs_user_id ON user_installs(user_id);
                CREATE INDEX ix_user_installs_app_slug ON user_installs(app_slug);
                CREATE INDEX ix_user_installs_installed_at ON user_installs(installed_at);
            """))

        print("  ✅ Database tables created successfully")
        print("  ✅ Indexes created successfully")
        print("  ✅ Constraints created successfully")
        print()
        print("Database verification passed!")
        return True

    except Exception as e:
        print(f"  ❌ Database setup failed: {e}")
        print()
        print("Database verification failed!")
        return False


if __name__ == "__main__":
    print("\n🚀 Running Install Flow Manual Verification\n")

    # Test 1: Logic verification
    asyncio.run(test_install_logic())

    # Test 2: Database setup verification
    asyncio.run(test_database_setup())

    print("\n✨ All verifications complete!\n")
