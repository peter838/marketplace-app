"""Install/Uninstall API - Track user app installations."""
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Request, HTTPException, status, Path
from slowapi import Limiter
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

from app.schemas.install import (
    InstallResponse,
    UninstallResponse,
    MyInstallsResponse,
    InstallStatusResponse,
    InstallError,
)
from app.services.install_service import InstallService
from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)
router = APIRouter(tags=["Install"])

# Configure rate limiter
limiter = Limiter(
    key_func=get_remote_address,
    storage_uri=settings.rate_limit_storage_url,
    default_limits=[settings.rate_limit_default]
)


def get_install_service():
    """Dependency to get install service."""
    return InstallService()


@router.post("/apps/{app_slug}/install", response_model=InstallResponse)
@limiter.limit("10/minute")
async def install_app(
    request: Request,
    app_slug: Annotated[str, Path(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")],
    service: InstallService = Depends(get_install_service),
) -> InstallResponse:
    """
    Install an app for the current user.
    
    - **app_slug**: App slug to install
    """
    try:
        result = await service.create_install(app_slug)
        logger.info(
            "App installed",
            app_slug=app_slug,
            install_id=result.install_id,
        )
        return result
    except ValueError as e:
        logger.warning("Failed to install app", app_slug=app_slug, error=str(e))
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Failed to install app", app_slug=app_slug, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to install app"
        )


@router.delete("/apps/{app_slug}/install", response_model=UninstallResponse)
@limiter.limit("10/minute")
async def uninstall_app(
    request: Request,
    app_slug: Annotated[str, Path(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")],
    service: InstallService = Depends(get_install_service),
) -> UninstallResponse:
    """
    Uninstall an app for the current user.
    
    - **app_slug**: App slug to uninstall
    """
    try:
        result = await service.remove_install(app_slug)
        logger.info(
            "App uninstalled",
            app_slug=app_slug,
        )
        return result
    except ValueError as e:
        logger.warning("Failed to uninstall app", app_slug=app_slug, error=str(e))
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Failed to uninstall app", app_slug=app_slug, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to uninstall app"
        )


@router.get("/my-installs", response_model=MyInstallsResponse)
@limiter.limit("60/minute")
async def get_my_installs(
    request: Request,
    service: InstallService = Depends(get_install_service),
) -> MyInstallsResponse:
    """
    Get all apps installed by the current user.
    """
    try:
        result = await service.get_my_installs()
        logger.info("User's installed apps retrieved")
        return result
    except Exception as e:
        logger.error("Failed to get installed apps", error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to retrieve installed apps"
        )


@router.get("/apps/{app_slug}/install-status", response_model=InstallStatusResponse)
@limiter.limit("60/minute")
async def get_install_status(
    request: Request,
    app_slug: Annotated[str, Path(min_length=1, max_length=100, pattern=r"^[a-z0-9-]+$")],
    service: InstallService = Depends(get_install_service),
) -> InstallStatusResponse:
    """
    Check if the current user has installed a specific app.
    
    - **app_slug**: App slug to check
    """
    try:
        result = await service.get_install_status(app_slug)
        logger.info("Install status checked", app_slug=app_slug, is_installed=result.is_installed)
        return result
    except ValueError as e:
        logger.warning("App not found", app_slug=app_slug, error=str(e))
        raise HTTPException(status_code=404, detail=str(e))
    except Exception as e:
        logger.error("Failed to check install status", app_slug=app_slug, error=str(e))
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Failed to check install status"
        )
