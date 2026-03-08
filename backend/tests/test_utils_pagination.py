"""
Tests for utils.pagination module
"""
import pytest
from typing import List

from app.utils.pagination import (
    PaginationParams,
    PaginatedResponse,
    normalize_pagination,
)


class TestPaginationParams:
    """Test PaginationParams model"""
    
    def test_default_values(self):
        """Test default pagination values"""
        params = PaginationParams()
        assert params.page == 1
        assert params.per_page == 20
    
    def test_custom_values(self):
        """Test custom pagination values"""
        params = PaginationParams(page=5, per_page=50)
        assert params.page == 5
        assert params.per_page == 50
    
    def test_offset_calculation(self):
        """Test offset calculation"""
        params = PaginationParams(page=1, per_page=20)
        assert params.offset == 0
        
        params = PaginationParams(page=2, per_page=20)
        assert params.offset == 20
        
        params = PaginationParams(page=5, per_page=10)
        assert params.offset == 40
    
    def test_limit_property(self):
        """Test limit property returns per_page"""
        params = PaginationParams(per_page=50)
        assert params.limit == 50


class TestPaginatedResponse:
    """Test PaginatedResponse model"""
    
    def test_create_paginated_response(self):
        """Test creating a paginated response"""
        items = ["item1", "item2", "item3"]
        response = PaginatedResponse.create(
            items=items,
            total=100,
            page=1,
            per_page=20,
        )
        
        assert response.items == items
        assert response.total == 100
        assert response.page == 1
        assert response.per_page == 20
        assert response.total_pages == 5
        assert response.has_next is True
        assert response.has_prev is False
    
    def test_paginated_response_first_page(self):
        """Test first page response"""
        response = PaginatedResponse.create(
            items=[1, 2, 3],
            total=100,
            page=1,
            per_page=10,
        )
        
        assert response.has_prev is False
        assert response.has_next is True
        assert response.total_pages == 10
    
    def test_paginated_response_last_page(self):
        """Test last page response"""
        response = PaginatedResponse.create(
            items=[91, 92, 93],
            total=93,
            page=10,
            per_page=10,
        )
        
        assert response.has_prev is True
        assert response.has_next is False
    
    def test_paginated_response_middle_page(self):
        """Test middle page response"""
        response = PaginatedResponse.create(
            items=[21, 22, 23],
            total=100,
            page=3,
            per_page=10,
        )
        
        assert response.has_prev is True
        assert response.has_next is True
    
    def test_paginated_response_empty_items(self):
        """Test response with empty items"""
        response = PaginatedResponse.create(
            items=[],
            total=0,
            page=1,
            per_page=20,
        )
        
        assert response.items == []
        assert response.total == 0
        assert response.total_pages == 1
        assert response.has_next is False
        assert response.has_prev is False
    
    def test_paginated_response_single_page(self):
        """Test response when all items fit on one page"""
        response = PaginatedResponse.create(
            items=[1, 2, 3],
            total=3,
            page=1,
            per_page=10,
        )
        
        assert response.total_pages == 1
        assert response.has_next is False
        assert response.has_prev is False
    
    def test_paginated_response_exact_page_boundary(self):
        """Test response when total is exact multiple of per_page"""
        response = PaginatedResponse.create(
            items=[1, 2, 3, 4, 5],
            total=20,
            page=4,
            per_page=5,
        )
        
        assert response.total_pages == 4
        assert response.has_next is False
        assert response.has_prev is True
    
    def test_paginated_response_with_generic_type(self):
        """Test paginated response with generic type"""
        from typing import List
        
        items: List[dict] = [{"id": 1}, {"id": 2}]
        response = PaginatedResponse[dict].create(
            items=items,
            total=2,
            page=1,
            per_page=10,
        )
        
        assert response.items == items
        assert isinstance(response.items[0], dict)


class TestNormalizePagination:
    """Test normalize_pagination function"""
    
    def test_default_values(self):
        """Test default pagination normalization"""
        result = normalize_pagination()
        
        assert result.page == 1
        assert result.per_page == 20
    
    def test_custom_values(self):
        """Test custom pagination values"""
        result = normalize_pagination(page=5, per_page=50)
        
        assert result.page == 5
        assert result.per_page == 50
    
    def test_normalize_page_less_than_one(self):
        """Test that page < 1 is normalized to 1"""
        result = normalize_pagination(page=0)
        assert result.page == 1
        
        result = normalize_pagination(page=-5)
        assert result.page == 1
    
    def test_normalize_per_page_less_than_one(self):
        """Test that per_page < 1 is normalized to default or 1"""
        # per_page=0 is normalized to default (20)
        result = normalize_pagination(per_page=0)
        assert result.per_page == 20
        
        # Negative values are normalized to 1
        result = normalize_pagination(per_page=-5)
        assert result.per_page == 1
    
    def test_normalize_per_page_above_max(self):
        """Test that per_page > max is normalized to max"""
        result = normalize_pagination(per_page=150, max_per_page=100)
        assert result.per_page == 100
    
    def test_normalize_per_page_at_max(self):
        """Test that per_page at max is accepted"""
        result = normalize_pagination(per_page=100, max_per_page=100)
        assert result.per_page == 100
    
    def test_normalize_custom_defaults(self):
        """Test normalization with custom defaults"""
        result = normalize_pagination(
            page=1,
            per_page=1,
            max_per_page=100,
            default_per_page=50,
        )
        
        # per_page=1 is valid, so it should be kept
        assert result.per_page == 1
    
    def test_normalize_none_values(self):
        """Test normalization with None values"""
        result = normalize_pagination(page=None, per_page=None)
        
        assert result.page == 1
        assert result.per_page == 20
    
    def test_normalize_returns_pagination_params(self):
        """Test that function returns PaginationParams instance"""
        result = normalize_pagination()
        
        assert isinstance(result, PaginationParams)
        assert hasattr(result, 'offset')
        assert hasattr(result, 'limit')
