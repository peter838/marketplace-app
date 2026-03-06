"""Standardized API response utilities."""
from typing import Generic, TypeVar, Any, Sequence
from pydantic import BaseModel, Field
from fastapi.responses import JSONResponse
from datetime import datetime

T = TypeVar("T")


class APIResponseMetadata(BaseModel):
    """Standard metadata for API responses."""
    timestamp: str = Field(default_factory=lambda: datetime.utcnow().isoformat())
    request_id: str | None = Field(default=None, description="Request tracking ID")
    api_version: str = Field(default="v1", description="API version")


class APIResponse(BaseModel, Generic[T]):
    """Standard API response wrapper."""
    success: bool = Field(description="Whether the request was successful")
    data: T | None = Field(default=None, description="Response data")
    error: str | None = Field(default=None, description="Error message if not successful")
    metadata: APIResponseMetadata = Field(default_factory=APIResponseMetadata)
    
    @classmethod
    def success_response(
        cls,
        data: T,
        request_id: str | None = None,
    ) -> "APIResponse[T]":
        """Create a successful response."""
        return cls(
            success=True,
            data=data,
            metadata=APIResponseMetadata(request_id=request_id),
        )
    
    @classmethod
    def error_response(
        cls,
        error: str,
        request_id: str | None = None,
    ) -> "APIResponse[Any]":
        """Create an error response."""
        return cls(
            success=False,
            error=error,
            metadata=APIResponseMetadata(request_id=request_id),
        )


class ListResponse(BaseModel, Generic[T]):
    """Standard list response with items and count."""
    items: Sequence[T] = Field(description="List of items")
    total: int = Field(description="Total count of items")
    
    @classmethod
    def create(cls, items: Sequence[T], total: int | None = None) -> "ListResponse[T]":
        """Create a list response."""
        return cls(
            items=items,
            total=total if total is not None else len(items),
        )


def create_success_response(
    data: Any,
    request_id: str | None = None,
    status_code: int = 200,
) -> JSONResponse:
    """Create a standardized success JSON response."""
    response = APIResponse.success_response(data=data, request_id=request_id)
    return JSONResponse(
        content=response.model_dump(),
        status_code=status_code,
    )


def create_error_response(
    error: str,
    request_id: str | None = None,
    status_code: int = 400,
) -> JSONResponse:
    """Create a standardized error JSON response."""
    response = APIResponse.error_response(error=error, request_id=request_id)
    return JSONResponse(
        content=response.model_dump(),
        status_code=status_code,
    )
