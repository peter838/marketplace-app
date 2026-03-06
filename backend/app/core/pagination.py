"""Pagination utilities for API responses."""
from typing import Generic, TypeVar, Sequence
from pydantic import BaseModel, Field
from math import ceil

T = TypeVar("T")


class PaginationParams(BaseModel):
    """Standard pagination parameters."""
    page: int = Field(default=1, ge=1, description="Page number (1-based)")
    per_page: int = Field(default=12, ge=1, le=100, description="Items per page")
    
    @property
    def offset(self) -> int:
        """Calculate database offset."""
        return (self.page - 1) * self.per_page
    
    @property
    def limit(self) -> int:
        """Return limit (alias for per_page)."""
        return self.per_page


class PageMetadata(BaseModel):
    """Pagination metadata for API responses."""
    page: int = Field(description="Current page number")
    per_page: int = Field(description="Items per page")
    total: int = Field(description="Total number of items")
    total_pages: int = Field(description="Total number of pages")
    has_next: bool = Field(description="Whether there is a next page")
    has_prev: bool = Field(description="Whether there is a previous page")
    next_page: int | None = Field(default=None, description="Next page number (if exists)")
    prev_page: int | None = Field(default=None, description="Previous page number (if exists)")


class PaginatedResponse(BaseModel, Generic[T]):
    """Generic paginated response wrapper."""
    items: Sequence[T] = Field(description="List of items for current page")
    pagination: PageMetadata = Field(description="Pagination metadata")
    
    @classmethod
    def create(
        cls,
        items: Sequence[T],
        total: int,
        page: int,
        per_page: int,
    ) -> "PaginatedResponse[T]":
        """
        Create a paginated response with calculated metadata.
        
        Args:
            items: Items for current page
            total: Total number of items across all pages
            page: Current page number
            per_page: Items per page
            
        Returns:
            PaginatedResponse with metadata
        """
        total_pages = max(1, ceil(total / per_page)) if total > 0 else 1
        has_next = page < total_pages
        has_prev = page > 1
        
        return cls(
            items=items,
            pagination=PageMetadata(
                page=page,
                per_page=per_page,
                total=total,
                total_pages=total_pages,
                has_next=has_next,
                has_prev=has_prev,
                next_page=page + 1 if has_next else None,
                prev_page=page - 1 if has_prev else None,
            )
        )


def paginate_sequence(
    items: Sequence[T],
    page: int = 1,
    per_page: int = 12,
) -> tuple[Sequence[T], PageMetadata]:
    """
    Paginate an in-memory sequence.
    
    Args:
        items: Full list of items
        page: Page number (1-based)
        per_page: Items per page
        
    Returns:
        Tuple of (paginated_items, metadata)
    """
    total = len(items)
    total_pages = max(1, ceil(total / per_page)) if total > 0 else 1
    
    # Ensure page is within bounds
    page = min(page, total_pages)
    
    start = (page - 1) * per_page
    end = start + per_page
    
    paginated_items = items[start:end]
    
    metadata = PageMetadata(
        page=page,
        per_page=per_page,
        total=total,
        total_pages=total_pages,
        has_next=page < total_pages,
        has_prev=page > 1,
        next_page=page + 1 if page < total_pages else None,
        prev_page=page - 1 if page > 1 else None,
    )
    
    return paginated_items, metadata
