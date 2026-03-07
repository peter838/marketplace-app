"""
API Versioning Strategy

Supports multiple versioning strategies:
- URL path versioning: /api/v1/...
- Header versioning: X-API-Version: 1
- Content negotiation: Accept: application/vnd.api+json;version=1
"""
from enum import Enum
from typing import Optional, Callable, Dict, Any, List
from dataclasses import dataclass
from datetime import datetime, timedelta
import re

from fastapi import Request, HTTPException, Depends
from fastapi.routing import APIRoute


class VersionStatus(Enum):
    """API version lifecycle status."""
    ACTIVE = "active"           # Current stable version
    DEPRECATED = "deprecated"   # Still supported but will be removed
    SUNSET = "sunset"          # No longer supported
    BETA = "beta"              # Preview/beta version


@dataclass
class APIVersion:
    """Represents an API version."""
    version: str
    status: VersionStatus
    release_date: datetime
    sunset_date: Optional[datetime] = None
    changes: List[str] = None
    deprecated_endpoints: List[str] = None
    
    def __post_init__(self):
        if self.changes is None:
            self.changes = []
        if self.deprecated_endpoints is None:
            self.deprecated_endpoints = []


class APIVersionManager:
    """Manages API versions and their lifecycle."""
    
    def __init__(self):
        self._versions: Dict[str, APIVersion] = {}
        self._current_version = "1"
        self._minimum_supported = "1"
        self._version_header = "X-API-Version"
        self._deprecation_header = "Deprecation"
        self._sunset_header = "Sunset"
    
    def register_version(self, version: APIVersion) -> None:
        """Register a new API version."""
        self._versions[version.version] = version
    
    def get_version(self, version: str) -> Optional[APIVersion]:
        """Get version information."""
        return self._versions.get(version)
    
    def is_supported(self, version: str) -> bool:
        """Check if version is still supported."""
        v = self._versions.get(version)
        if not v:
            return False
        return v.status != VersionStatus.SUNSET
    
    def is_deprecated(self, version: str) -> bool:
        """Check if version is deprecated."""
        v = self._versions.get(version)
        if not v:
            return False
        return v.status == VersionStatus.DEPRECATED
    
    def get_current_version(self) -> str:
        """Get current stable version."""
        return self._current_version
    
    def set_current_version(self, version: str) -> None:
        """Set current stable version."""
        self._current_version = version
    
    def extract_version_from_path(self, path: str) -> Optional[str]:
        """Extract version from URL path (e.g., /api/v1/... -> 1)."""
        match = re.search(r'/api/v(\d+)', path)
        return match.group(1) if match else None
    
    def extract_version_from_header(self, request: Request) -> Optional[str]:
        """Extract version from request header."""
        return request.headers.get(self._version_header)
    
    def extract_version_from_accept(self, request: Request) -> Optional[str]:
        """Extract version from Accept header."""
        accept = request.headers.get("Accept", "")
        match = re.search(r'version=(\d+)', accept)
        return match.group(1) if match else None
    
    def determine_version(self, request: Request) -> str:
        """Determine API version from request."""
        # Priority: URL path > Header > Accept header > Default
        
        # Try URL path first
        version = self.extract_version_from_path(str(request.url.path))
        if version:
            return version
        
        # Try custom header
        version = self.extract_version_from_header(request)
        if version:
            return version
        
        # Try Accept header
        version = self.extract_version_from_accept(request)
        if version:
            return version
        
        # Default to current version
        return self._current_version
    
    def validate_version(self, version: str) -> None:
        """Validate version and raise if unsupported."""
        if not self.is_supported(version):
            raise HTTPException(
                status_code=410,
                detail={
                    "error": "API version no longer supported",
                    "version": version,
                    "current_version": self._current_version,
                    "minimum_supported": self._minimum_supported,
                }
            )
    
    def add_version_headers(self, response: Any, version: str) -> None:
        """Add version-related headers to response."""
        v = self._versions.get(version)
        if not v:
            return
        
        # Add deprecation warning
        if v.status == VersionStatus.DEPRECATED and v.sunset_date:
            response.headers[self._deprecation_header] = "true"
            response.headers[self._sunset_header] = v.sunset_date.isoformat()
        
        # Add API version info
        response.headers[self._version_header] = version


# Global version manager
version_manager = APIVersionManager()


def get_api_version(request: Request) -> str:
    """Dependency to extract API version from request."""
    version = version_manager.determine_version(request)
    version_manager.validate_version(version)
    return version


class VersionedAPIRoute(APIRoute):
    """Custom API route that handles versioning."""
    
    def get_route_handler(self):
        original_route_handler = super().get_route_handler()
        
        async def custom_route_handler(request: Request):
            # Determine and validate version
            version = version_manager.determine_version(request)
            version_manager.validate_version(version)
            
            # Store version in request state
            request.state.api_version = version
            
            # Process request
            response = await original_route_handler(request)
            
            # Add version headers
            version_manager.add_version_headers(response, version)
            
            return response
        
        return custom_route_handler


class VersionedAPIRouter:
    """Router that supports multiple API versions."""
    
    def __init__(self):
        self._routes: Dict[str, List[Dict[str, Any]]] = {}
    
    def add_route(
        self,
        path: str,
        endpoint: Callable,
        methods: List[str],
        version: str = "1",
        **kwargs
    ) -> None:
        """Add a route for a specific version."""
        if version not in self._routes:
            self._routes[version] = []
        
        self._routes[version].append({
            "path": path,
            "endpoint": endpoint,
            "methods": methods,
            "kwargs": kwargs,
        })
    
    def get_routes(self, version: Optional[str] = None) -> List[Dict[str, Any]]:
        """Get routes for a version (or all if version is None)."""
        if version:
            return self._routes.get(version, [])
        
        all_routes = []
        for routes in self._routes.values():
            all_routes.extend(routes)
        return all_routes


# Initialize default versions
def init_default_versions():
    """Initialize default API versions."""
    version_manager.register_version(APIVersion(
        version="1",
        status=VersionStatus.ACTIVE,
        release_date=datetime(2024, 1, 1),
        changes=["Initial API release"]
    ))
    
    version_manager.register_version(APIVersion(
        version="2",
        status=VersionStatus.BETA,
        release_date=datetime(2024, 6, 1),
        changes=["Enhanced search", "Bulk operations", "Webhook delivery"]
    ))


# Initialize on module load
init_default_versions()
