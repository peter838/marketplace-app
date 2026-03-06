"""Standardized API response utilities."""
from typing import Any, Dict, Optional, List, TypeVar, Generic
from pydantic import BaseModel
from fastapi.responses import JSONResponse

T = TypeVar('T')


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""
    success: bool
    data: Optional[T] = None
    error: Optional[str] = None
    message: Optional[str] = None
    meta: Optional[Dict[str, Any]] = None
    
    @classmethod
    def success_response(
        cls,
        data: T,
        message: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None
    ) -> "APIResponse[T]":
        """Create a successful response."""
        return cls(
            success=True,
            data=data,
            message=message,
            meta=meta
        )
    
    @classmethod
    def error_response(
        cls,
        error: str,
        message: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None
    ) -> "APIResponse[T]":
        """Create an error response."""
        return cls(
            success=False,
            error=error,
            message=message,
            meta=meta
        )


class ErrorDetail(BaseModel):
    """Detailed error information."""
    field: Optional[str] = None
    message: str
    code: Optional[str] = None


class ValidationErrorResponse(BaseModel):
    """Validation error response format."""
    success: bool = False
    error: str = "Validation error"
    errors: List[ErrorDetail]
    
    @classmethod
    def from_pydantic_errors(cls, errors: List[Dict[str, Any]]) -> "ValidationErrorResponse":
        """Convert Pydantic validation errors to standard format."""
        error_details = []
        for error in errors:
            location = error.get("loc", [])
            field = location[-1] if location else None
            error_details.append(
                ErrorDetail(
                    field=field,
                    message=error.get("msg", "Unknown error"),
                    code=error.get("type", "validation_error")
                )
            )
        return cls(errors=error_details)


def create_list_response(
    items: List[T],
    total: int,
    page: int,
    per_page: int,
    message: Optional[str] = None
) -> Dict[str, Any]:
    """Create a standardized list response."""
    total_pages = (total + per_page - 1) // per_page if total > 0 else 1
    
    return {
        "success": True,
        "data": items,
        "meta": {
            "pagination": {
                "total": total,
                "page": page,
                "per_page": per_page,
                "total_pages": max(1, total_pages),
                "has_next": page < total_pages,
                "has_prev": page > 1
            }
        },
        "message": message
    }


def create_error_response(
    status_code: int,
    error: str,
    details: Optional[List[ErrorDetail]] = None,
    request_id: Optional[str] = None
) -> JSONResponse:
    """Create a standardized error JSON response."""
    content = {
        "success": False,
        "error": error,
    }
    
    if details:
        content["details"] = [detail.model_dump() for detail in details]
    
    if request_id:
        content["request_id"] = request_id
    
    return JSONResponse(
        status_code=status_code,
        content=content
    )
