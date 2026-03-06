"""
Enhanced API response utilities with standardized error handling.
Provides consistent response formats across all API endpoints.
"""
from dataclasses import dataclass, asdict
from enum import Enum
from typing import Any, Dict, Generic, List, Optional, TypeVar, Union

from fastapi import HTTPException, status
from pydantic import BaseModel


class ErrorCode(Enum):
    """Standardized error codes for API responses."""
    # General errors
    UNKNOWN_ERROR = "UNKNOWN_ERROR"
    VALIDATION_ERROR = "VALIDATION_ERROR"
    NOT_FOUND = "NOT_FOUND"
    UNAUTHORIZED = "UNAUTHORIZED"
    FORBIDDEN = "FORBIDDEN"
    RATE_LIMITED = "RATE_LIMITED"
    
    # File upload errors
    FILE_TOO_LARGE = "FILE_TOO_LARGE"
    INVALID_FILE_TYPE = "INVALID_FILE_TYPE"
    FILE_UPLOAD_FAILED = "FILE_UPLOAD_FAILED"
    
    # Database errors
    DATABASE_ERROR = "DATABASE_ERROR"
    DUPLICATE_ENTRY = "DUPLICATE_ENTRY"
    
    # External service errors
    EXTERNAL_SERVICE_ERROR = "EXTERNAL_SERVICE_ERROR"
    CACHE_ERROR = "CACHE_ERROR"


@dataclass
class APIError:
    """Structured API error information."""
    code: str
    message: str
    details: Optional[Dict[str, Any]] = None
    field_errors: Optional[Dict[str, List[str]]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {
            "code": self.code,
            "message": self.message,
        }
        if self.details:
            result["details"] = self.details
        if self.field_errors:
            result["field_errors"] = self.field_errors
        return result


@dataclass
class APIResponse:
    """Standard API response wrapper."""
    success: bool
    data: Optional[Any] = None
    error: Optional[APIError] = None
    meta: Optional[Dict[str, Any]] = None
    
    def to_dict(self) -> Dict[str, Any]:
        result = {"success": self.success}
        if self.data is not None:
            result["data"] = self.data
        if self.error:
            result["error"] = self.error.to_dict()
        if self.meta:
            result["meta"] = self.meta
        return result


class APIException(HTTPException):
    """Custom HTTP exception with structured error information."""
    
    def __init__(
        self,
        status_code: int,
        error_code: ErrorCode,
        message: str,
        details: Optional[Dict[str, Any]] = None,
        field_errors: Optional[Dict[str, List[str]]] = None,
        headers: Optional[Dict[str, str]] = None,
    ):
        self.error_code = error_code
        self.details = details
        self.field_errors = field_errors
        
        error = APIError(
            code=error_code.value,
            message=message,
            details=details,
            field_errors=field_errors,
        )
        
        super().__init__(
            status_code=status_code,
            detail=error.to_dict(),
            headers=headers,
        )


# Convenience exception classes
class ValidationException(APIException):
    """Raised when request validation fails."""
    
    def __init__(
        self,
        message: str = "Validation failed",
        field_errors: Optional[Dict[str, List[str]]] = None,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            error_code=ErrorCode.VALIDATION_ERROR,
            message=message,
            field_errors=field_errors,
            details=details,
        )


class NotFoundException(APIException):
    """Raised when a resource is not found."""
    
    def __init__(
        self,
        resource_type: str = "Resource",
        resource_id: Optional[str] = None,
    ):
        message = f"{resource_type} not found"
        if resource_id:
            message = f"{resource_type} '{resource_id}' not found"
        
        super().__init__(
            status_code=status.HTTP_404_NOT_FOUND,
            error_code=ErrorCode.NOT_FOUND,
            message=message,
            details={"resource_type": resource_type, "resource_id": resource_id},
        )


class UnauthorizedException(APIException):
    """Raised when authentication is required or fails."""
    
    def __init__(self, message: str = "Authentication required"):
        super().__init__(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code=ErrorCode.UNAUTHORIZED,
            message=message,
            headers={"WWW-Authenticate": "Bearer"},
        )


class ForbiddenException(APIException):
    """Raised when user lacks permission."""
    
    def __init__(self, message: str = "Permission denied"):
        super().__init__(
            status_code=status.HTTP_403_FORBIDDEN,
            error_code=ErrorCode.FORBIDDEN,
            message=message,
        )


class RateLimitException(APIException):
    """Raised when rate limit is exceeded."""
    
    def __init__(
        self,
        message: str = "Rate limit exceeded",
        retry_after: Optional[int] = None,
    ):
        headers = {}
        if retry_after:
            headers["Retry-After"] = str(retry_after)
        
        super().__init__(
            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
            error_code=ErrorCode.RATE_LIMITED,
            message=message,
            headers=headers,
        )


class FileUploadException(APIException):
    """Raised when file upload fails validation."""
    
    def __init__(
        self,
        message: str,
        error_code: ErrorCode = ErrorCode.INVALID_FILE_TYPE,
        details: Optional[Dict[str, Any]] = None,
    ):
        super().__init__(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code=error_code,
            message=message,
            details=details,
        )


# Response helper functions
def success_response(
    data: Any,
    meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a successful API response."""
    return APIResponse(success=True, data=data, meta=meta).to_dict()


def error_response(
    error_code: ErrorCode,
    message: str,
    details: Optional[Dict[str, Any]] = None,
    field_errors: Optional[Dict[str, List[str]]] = None,
) -> Dict[str, Any]:
    """Create an error API response."""
    error = APIError(
        code=error_code.value,
        message=message,
        details=details,
        field_errors=field_errors,
    )
    return APIResponse(success=False, error=error).to_dict()


def paginated_response(
    items: List[Any],
    total: int,
    page: int,
    per_page: int,
    additional_meta: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Create a paginated API response."""
    pages = (total + per_page - 1) // per_page if per_page > 0 else 1
    
    meta = {
        "pagination": {
            "total": total,
            "page": page,
            "per_page": per_page,
            "pages": pages,
            "has_next": page < pages,
            "has_prev": page > 1,
        }
    }
    
    if additional_meta:
        meta.update(additional_meta)
    
    return success_response(data=items, meta=meta)
