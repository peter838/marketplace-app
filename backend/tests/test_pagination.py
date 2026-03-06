"""Tests for pagination utilities."""
import pytest
from app.core.pagination import (
    PaginationParams,
    PageMetadata,
    PaginatedResponse,
    paginate_sequence,
)


class TestPaginationParams:
    """Test PaginationParams model."""
    
    def test_default_values(self):
        """Default values should be set correctly."""
        params = PaginationParams()
        assert params.page == 1
        assert params.per_page == 12
    
    def test_custom_values(self):
        """Custom values should be accepted."""
        params = PaginationParams(page=3, per_page=25)
        assert params.page == 3
        assert params.per_page == 25
    
    def test_offset_calculation(self):
        """Offset should be calculated correctly."""
        params = PaginationParams(page=3, per_page=10)
        assert params.offset == 20
    
    def test_limit_alias(self):
        """Limit should be alias for per_page."""
        params = PaginationParams(per_page=20)
        assert params.limit == 20


class TestPageMetadata:
    """Test PageMetadata model."""
    
    def test_basic_properties(self):
        """Basic properties should be set correctly."""
        meta = PageMetadata(
            page=2,
            per_page=10,
            total=50,
            total_pages=5,
            has_next=True,
            has_prev=True,
            next_page=3,
            prev_page=1,
        )
        assert meta.page == 2
        assert meta.has_next is True
        assert meta.has_prev is True


class TestPaginatedResponse:
    """Test PaginatedResponse model."""
    
    def test_create_basic(self):
        """Should create response with correct metadata."""
        items = [1, 2, 3]
        response = PaginatedResponse.create(
            items=items,
            total=100,
            page=1,
            per_page=10,
        )
        
        assert response.items == items
        assert response.pagination.total == 100
        assert response.pagination.total_pages == 10
        assert response.pagination.has_next is True
        assert response.pagination.has_prev is False
    
    def test_create_last_page(self):
        """Last page should not have next."""
        response = PaginatedResponse.create(
            items=[1, 2],
            total=12,
            page=2,
            per_page=10,
        )
        
        assert response.pagination.has_next is False
        assert response.pagination.has_prev is True
        assert response.pagination.next_page is None
        assert response.pagination.prev_page == 1
    
    def test_create_single_page(self):
        """Single page should not have next or prev."""
        response = PaginatedResponse.create(
            items=[1, 2, 3],
            total=3,
            page=1,
            per_page=10,
        )
        
        assert response.pagination.has_next is False
        assert response.pagination.has_prev is False
        assert response.pagination.total_pages == 1
    
    def test_create_empty(self):
        """Empty result should still have one page."""
        response = PaginatedResponse.create(
            items=[],
            total=0,
            page=1,
            per_page=10,
        )
        
        assert response.pagination.total_pages == 1
        assert response.pagination.has_next is False


class TestPaginateSequence:
    """Test paginate_sequence function."""
    
    def test_paginates_correctly(self):
        """Should return correct slice of items."""
        items = list(range(100))
        result, meta = paginate_sequence(items, page=2, per_page=10)
        
        assert result == list(range(10, 20))
        assert meta.page == 2
        assert meta.total == 100
    
    def test_last_page_partial(self):
        """Last page may have fewer items."""
        items = list(range(25))
        result, meta = paginate_sequence(items, page=3, per_page=10)
        
        assert result == [20, 21, 22, 23, 24]
        assert len(result) == 5
    
    def test_page_beyond_range(self):
        """Page beyond range should return last page."""
        items = list(range(20))
        result, meta = paginate_sequence(items, page=10, per_page=10)
        
        assert meta.page == 2  # Adjusted to last page
        assert result == list(range(10, 20))
