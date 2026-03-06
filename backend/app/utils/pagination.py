"""Pagination utilities for API responses."""
from typing import TypeVar, Generic, List, Optional
from pydantic import BaseModel

T = TypeVar('T')


class PaginationParams(BaseModel):
    """Standard pagination parameters."""
    page: int = 1
    per_page: int = 20
    
    @property
    def offset(self) -> int:
        """Calculate offset for database queries."""
        return (self.page - 1) * self.per_page
    
    @property
    def limit(self) -> int:
        """Return limit for database queries."""
        return self.per_page


class PaginatedResponse(BaseModel, Generic[T]):
    """Standard paginated response format."""
    items: List[T]
    total: int
    page: int
    per_page: int
    total_pages: int
    has_next: bool
    has_prev: bool
    
    @classmethod
    def create(
        cls,
        items: List[T],
        total: int,
        page: int,
        per_page: int
    ) -> "PaginatedResponse[T]":
        """Create a paginated response."""
        total_pages = (total + per_page - 1) // per_page if total > 0 else 1
        return cls(
            items=items,
            total=total,
            page=page,
            per_page=per_page,
            total_pages=max(1, total_pages),
            has_next=page < total_pages,
            has_prev=page > 1
        )


def normalize_pagination(
    page: Optional[int] = None,
    per_page: Optional[int] = None,
    max_per_page: int = 100,
    default_per_page: int = 20
) -> PaginationParams:
    """Normalize pagination parameters with sensible defaults."""
    page = max(1, page or 1)
    per_page = min(max_per_page, max(1, per_page or default_per_page))
    return PaginationParams(page=page, per_page=per_page)
