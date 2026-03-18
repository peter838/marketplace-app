"""Install service - Track user app installations."""
from datetime import datetime, timezone
from typing import Optional
import uuid

from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.schemas.install import (
    InstallResponse,
    UninstallResponse,
    InstalledApp,
    MyInstallsResponse,
    InstallStatusResponse,
)


class InstallService:
    """Service for managing user installations."""

    def __init__(self, db: AsyncSession):
        """Initialize with database session."""
        self.db = db

    async def create_install(self, app_slug: str) -> InstallResponse:
        """
        Create install record for current user.
        
        Args:
            app_slug: Slug of app to install
            
        Returns:
            InstallResponse with details
            
        Raises:
            ValueError: If app not found or already installed
        """
        # Get app
        from app.models.app import App
        app_result = await self.db.execute(
            select(App).where(App.slug == app_slug)
        )
        app = app_result.scalar_one_or_none()

        if not app:
            raise ValueError(f"App not found: {app_slug}")

        # Check if already installed
        from app.models.install import UserInstall
        existing_result = await self.db.execute(
            select(UserInstall).where(
                and_(
                    UserInstall.app_slug == app_slug,
                    UserInstall.user_id == self._get_user_id()
                )
            )
        )
        existing = existing_result.scalar_one_or_none()

        if existing:
            raise ValueError(f"App already installed: {app_slug}")

        # Create install record
        user_id = self._get_user_id()
        install = UserInstall(
            user_id=user_id,
            app_slug=app_slug,
            installed_at=datetime.now(timezone.utc)
        )
        self.db.add(install)

        # Increment install count
        app.install_count += 1

        # Commit changes
        await self.db.commit()
        await self.db.refresh(install)

        install_id = str(install.id) if getattr(install, "id", None) else ""
        installed_at = (
            install.installed_at.isoformat()
            if getattr(install, "installed_at", None)
            else datetime.now(timezone.utc).isoformat()
        )

        return InstallResponse(
            app_slug=app_slug,
            install_id=install_id,
            installed_at=installed_at,
            message="App installed successfully"
        )

    async def remove_install(self, app_slug: str) -> UninstallResponse:
        """
        Remove install record for current user.
        
        Args:
            app_slug: Slug of app to uninstall
            
        Returns:
            UninstallResponse with details
            
        Raises:
            ValueError: If app not found or not installed
        """
        from app.models.install import UserInstall

        # Get install record
        install_result = await self.db.execute(
            select(UserInstall).where(
                and_(
                    UserInstall.app_slug == app_slug,
                    UserInstall.user_id == self._get_user_id()
                )
            )
        )
        install = install_result.scalar_one_or_none()

        if not install:
            raise ValueError(f"App not installed: {app_slug}")

        # Get app to decrement count
        from app.models.app import App
        app_result = await self.db.execute(
            select(App).where(App.slug == app_slug)
        )
        app = app_result.scalar_one_or_none()

        if not app:
            raise ValueError(f"App not found: {app_slug}")

        # Delete install record
        await self.db.delete(install)

        # Decrement install count
        app.install_count = max(0, app.install_count - 1)

        # Commit changes
        await self.db.commit()

        return UninstallResponse(
            app_slug=app_slug,
            uninstalled_at=datetime.now(timezone.utc).isoformat(),
            message="App uninstalled successfully"
        )

    async def get_my_installs(self) -> MyInstallsResponse:
        """
        Get all apps installed by current user.
        
        Returns:
            MyInstallsResponse with list of installed apps
        """
        from app.models.install import UserInstall
        from app.models.app import App

        # Get install records
        result = await self.db.execute(
            select(UserInstall)
            .where(UserInstall.user_id == self._get_user_id())
            .order_by(UserInstall.installed_at.desc())
        )
        installs = result.scalars().all()

        # Get app details for each install
        app_slugs = [install.app_slug for install in installs]
        if not app_slugs:
            return MyInstallsResponse(apps=[])

        app_result = await self.db.execute(
            select(App).where(App.slug.in_(app_slugs))
        )
        apps = {app.slug: app for app in app_result.scalars().all()}

        # Build response
        installed_apps = [
            InstalledApp(
                slug=install.app_slug,
                app_name=apps[install.app_slug].name,
                installed_at=install.installed_at.isoformat()
            )
            for install in installs
        ]

        return MyInstallsResponse(apps=installed_apps)

    async def get_install_status(self, app_slug: str) -> InstallStatusResponse:
        """
        Check if current user has app installed.
        
        Args:
            app_slug: App slug to check
            
        Returns:
            InstallStatusResponse with current status
        """
        from app.models.install import UserInstall

        # Check for existing install
        result = await self.db.execute(
            select(UserInstall).where(
                and_(
                    UserInstall.app_slug == app_slug,
                    UserInstall.user_id == self._get_user_id()
                )
            )
        )
        install = result.scalar_one_or_none()

        if install:
            return InstallStatusResponse(
                app_slug=app_slug,
                is_installed=True,
                installed_at=install.installed_at.isoformat()
            )
        else:
            return InstallStatusResponse(
                app_slug=app_slug,
                is_installed=False
            )

    def _get_user_id(self) -> str:
        """
        Get current user ID from authentication context.
        
        TODO: Implement actual authentication middleware.
        For now, return a placeholder user ID.
        """
        # This should come from auth context (e.g., JWT, session)
        # Placeholder implementation
        return "placeholder-user-id"
