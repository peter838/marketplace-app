"""Install API schemas."""
from datetime import datetime
from typing import Optional

from pydantic import BaseModel, Field


class InstallResponse(BaseModel):
    """Response after successful installation."""
    success: bool = Field(True, description="Operation was successful")
    app_slug: str = Field(..., description="Slug of the installed app")
    install_id: str = Field(..., description="Unique install ID")
    installed_at: str = Field(..., description="ISO 8601 timestamp of installation")
    message: str = Field(default="App installed successfully", description="User-facing message")


class UninstallResponse(BaseModel):
    """Response after successful uninstallation."""
    success: bool = Field(True, description="Operation was successful")
    app_slug: str = Field(..., description="Slug of the uninstalled app")
    uninstalled_at: str = Field(..., description="ISO 8601 timestamp of uninstallation")
    message: str = Field(default="App uninstalled successfully", description="User-facing message")


class InstalledApp(BaseModel):
    """Installed app for user."""
    slug: str = Field(..., description="App slug")
    app_name: str = Field(..., description="App name")
    installed_at: str = Field(..., description="ISO 8601 timestamp of installation")


class MyInstallsResponse(BaseModel):
    """Response with user's installed apps."""
    success: bool = Field(True, description="Operation was successful")
    apps: list[InstalledApp] = Field(default_factory=list, description="List of installed apps")


class InstallStatusResponse(BaseModel):
    """Response with install status."""
    success: bool = Field(True, description="Operation was successful")
    app_slug: str = Field(..., description="App slug")
    is_installed: bool = Field(..., description="Whether user has this app installed")
    installed_at: Optional[str] = Field(None, description="Installation timestamp if installed")


class InstallError(BaseModel):
    """Error response structure."""
    success: bool = Field(False, description="Operation failed")
    error: str = Field(..., description="Error message")
    code: Optional[str] = Field(None, description="Error code for programmatic handling")
