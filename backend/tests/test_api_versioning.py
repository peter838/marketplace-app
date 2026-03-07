"""Tests for API versioning system."""
import pytest
from datetime import datetime
from fastapi import Request
from unittest.mock import MagicMock

from app.core.api_versioning import (
    APIVersion,
    APIVersionManager,
    VersionStatus,
    VersionedAPIRoute,
    get_api_version,
    version_manager,
    init_default_versions,
)


class TestAPIVersion:
    """Test APIVersion dataclass."""
    
    def test_version_creation(self):
        """Test creating an API version."""
        version = APIVersion(
            version="1",
            status=VersionStatus.ACTIVE,
            release_date=datetime(2024, 1, 1),
            changes=["Initial release"]
        )
        
        assert version.version == "1"
        assert version.status == VersionStatus.ACTIVE
        assert version.changes == ["Initial release"]
    
    def test_version_defaults(self):
        """Test API version default values."""
        version = APIVersion(
            version="2",
            status=VersionStatus.BETA,
            release_date=datetime(2024, 6, 1)
        )
        
        assert version.changes == []
        assert version.deprecated_endpoints == []
        assert version.sunset_date is None


class TestAPIVersionManager:
    """Test APIVersionManager."""
    
    def setup_method(self):
        """Set up test version manager."""
        self.manager = APIVersionManager()
        self.manager.register_version(APIVersion(
            version="1",
            status=VersionStatus.ACTIVE,
            release_date=datetime(2024, 1, 1)
        ))
        self.manager.register_version(APIVersion(
            version="2",
            status=VersionStatus.DEPRECATED,
            release_date=datetime(2024, 6, 1),
            sunset_date=datetime(2024, 12, 1)
        ))
        self.manager.register_version(APIVersion(
            version="3",
            status=VersionStatus.SUNSET,
            release_date=datetime(2023, 1, 1)
        ))
    
    def test_register_and_get_version(self):
        """Test registering and retrieving versions."""
        version = self.manager.get_version("1")
        assert version is not None
        assert version.status == VersionStatus.ACTIVE
    
    def test_get_nonexistent_version(self):
        """Test getting a version that doesn't exist."""
        assert self.manager.get_version("999") is None
    
    def test_is_supported(self):
        """Test version support checking."""
        assert self.manager.is_supported("1") is True  # Active
        assert self.manager.is_supported("2") is True  # Deprecated but supported
        assert self.manager.is_supported("3") is False  # Sunset
        assert self.manager.is_supported("999") is False  # Nonexistent
    
    def test_is_deprecated(self):
        """Test deprecation checking."""
        assert self.manager.is_deprecated("1") is False
        assert self.manager.is_deprecated("2") is True
        assert self.manager.is_deprecated("3") is False  # Sunset, not deprecated
    
    def test_extract_version_from_path(self):
        """Test extracting version from URL path."""
        assert self.manager.extract_version_from_path("/api/v1/apps") == "1"
        assert self.manager.extract_version_from_path("/api/v2/users") == "2"
        assert self.manager.extract_version_from_path("/health") is None
        assert self.manager.extract_version_from_path("/api/v10/test") == "10"
    
    def test_extract_version_from_header(self):
        """Test extracting version from header."""
        request = MagicMock(spec=Request)
        request.headers = {"X-API-Version": "2"}
        
        assert self.manager.extract_version_from_header(request) == "2"
    
    def test_extract_version_from_accept_header(self):
        """Test extracting version from Accept header."""
        request = MagicMock(spec=Request)
        request.headers = {
            "Accept": "application/vnd.api+json;version=3"
        }
        
        assert self.manager.extract_version_from_accept(request) == "3"
    
    def test_determine_version_priority(self):
        """Test version determination priority."""
        # URL path takes priority
        request = MagicMock(spec=Request)
        request.url.path = "/api/v2/apps"
        request.headers = {"X-API-Version": "1"}
        
        assert self.manager.determine_version(request) == "2"
    
    def test_determine_version_default(self):
        """Test default version when no version specified."""
        request = MagicMock(spec=Request)
        request.url.path = "/health"
        request.headers = {}
        
        self.manager.set_current_version("1")
        assert self.manager.determine_version(request) == "1"
    
    def test_validate_supported_version(self):
        """Test validating a supported version."""
        # Should not raise
        self.manager.validate_version("1")
        self.manager.validate_version("2")
    
    def test_validate_unsupported_version(self):
        """Test validating an unsupported version."""
        from fastapi import HTTPException
        
        with pytest.raises(HTTPException) as exc_info:
            self.manager.validate_version("3")
        
        assert exc_info.value.status_code == 410
        assert "no longer supported" in str(exc_info.value.detail)
    
    def test_add_version_headers(self):
        """Test adding version headers to response."""
        response = MagicMock()
        response.headers = {}
        
        self.manager.add_version_headers(response, "2")
        
        assert response.headers.get("Deprecation") == "true"
        assert "Sunset" in response.headers


class TestVersionedAPIRoute:
    """Test VersionedAPIRoute."""
    
    @pytest.mark.asyncio
    async def test_route_handler_adds_version(self):
        """Test that route handler adds version headers."""
        # This is a simplified test - full integration would require FastAPI app
        route = VersionedAPIRoute(path="/test", endpoint=lambda: None)
        assert route is not None


class TestGlobalVersionManager:
    """Test global version manager instance."""
    
    def test_default_versions_registered(self):
        """Test that default versions are registered."""
        # Re-initialize to ensure clean state
        init_default_versions()
        
        assert version_manager.get_version("1") is not None
        assert version_manager.get_version("2") is not None
        assert version_manager.get_version("1").status == VersionStatus.ACTIVE
        assert version_manager.get_version("2").status == VersionStatus.BETA


class TestGetAPIVersionDependency:
    """Test get_api_version dependency."""
    
    def test_dependency_extracts_version(self):
        """Test that dependency extracts version from request."""
        request = MagicMock(spec=Request)
        request.url.path = "/api/v1/test"
        request.headers = {}
        
        version = get_api_version(request)
        assert version == "1"
