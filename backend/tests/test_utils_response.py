"""
Tests for utils.response module
"""
import pytest
from typing import Dict, Any, List, Optional

from app.utils.response import (
    APIResponse,
    ErrorDetail,
    ValidationErrorResponse,
    create_list_response,
    create_error_response,
)


class TestAPIResponse:
    """Test APIResponse model"""
    
    def test_create_success_response(self):
        """Test creating a success response"""
        response = APIResponse.success_response(
            data={"id": 1, "name": "Test"},
            message="Operation successful",
        )
        
        assert response.success is True
        assert response.data == {"id": 1, "name": "Test"}
        assert response.message == "Operation successful"
        assert response.error is None
        assert response.meta is None
    
    def test_create_success_response_with_meta(self):
        """Test creating a success response with metadata"""
        meta = {"timestamp": "2024-01-01", "version": "1.0"}
        response = APIResponse.success_response(
            data={"items": []},
            message="Success",
            meta=meta,
        )
        
        assert response.meta == meta
    
    def test_create_error_response(self):
        """Test creating an error response"""
        response = APIResponse.error_response(
            error="NotFound",
            message="Resource not found",
        )
        
        assert response.success is False
        assert response.error == "NotFound"
        assert response.message == "Resource not found"
        assert response.data is None
    
    def test_create_error_response_with_meta(self):
        """Test creating an error response with metadata"""
        meta = {"request_id": "abc123"}
        response = APIResponse.error_response(
            error="ValidationError",
            message="Invalid input",
            meta=meta,
        )
        
        assert response.meta == meta
    
    def test_api_response_with_generic_type(self):
        """Test APIResponse with generic type parameter"""
        response = APIResponse[dict].success_response(
            data={"key": "value"},
        )
        
        assert response.data == {"key": "value"}
    
    def test_api_response_default_values(self):
        """Test APIResponse default values"""
        response = APIResponse(success=True)
        
        assert response.success is True
        assert response.data is None
        assert response.error is None
        assert response.message is None
        assert response.meta is None


class TestErrorDetail:
    """Test ErrorDetail model"""
    
    def test_create_error_detail(self):
        """Test creating an error detail"""
        detail = ErrorDetail(
            field="email",
            message="Invalid email format",
            code="invalid_email",
        )
        
        assert detail.field == "email"
        assert detail.message == "Invalid email format"
        assert detail.code == "invalid_email"
    
    def test_error_detail_optional_field(self):
        """Test error detail with optional field"""
        detail = ErrorDetail(
            message="Something went wrong",
        )
        
        assert detail.field is None
        assert detail.message == "Something went wrong"
        assert detail.code is None
    
    def test_error_detail_model_dump(self):
        """Test error detail can be dumped to dict"""
        detail = ErrorDetail(
            field="username",
            message="Required",
            code="required",
        )
        
        dumped = detail.model_dump()
        assert dumped == {
            "field": "username",
            "message": "Required",
            "code": "required",
        }


class TestValidationErrorResponse:
    """Test ValidationErrorResponse model"""
    
    def test_default_values(self):
        """Test default validation error response values"""
        response = ValidationErrorResponse(errors=[])
        
        assert response.success is False
        assert response.error == "Validation error"
        assert response.errors == []
    
    def test_from_pydantic_errors(self):
        """Test creating response from Pydantic errors"""
        pydantic_errors = [
            {
                "loc": ["body", "email"],
                "msg": "Invalid email",
                "type": "value_error",
            },
            {
                "loc": ["body", "age"],
                "msg": "Must be positive",
                "type": "value_error",
            },
        ]
        
        response = ValidationErrorResponse.from_pydantic_errors(pydantic_errors)
        
        assert response.success is False
        assert response.error == "Validation error"
        assert len(response.errors) == 2
        
        assert response.errors[0].field == "email"
        assert response.errors[0].message == "Invalid email"
        assert response.errors[0].code == "value_error"
        
        assert response.errors[1].field == "age"
        assert response.errors[1].message == "Must be positive"
    
    def test_from_pydantic_errors_empty_loc(self):
        """Test handling errors with empty location"""
        pydantic_errors = [
            {
                "loc": [],
                "msg": "General error",
                "type": "value_error",
            },
        ]
        
        response = ValidationErrorResponse.from_pydantic_errors(pydantic_errors)
        
        assert response.errors[0].field is None
        assert response.errors[0].message == "General error"
    
    def test_from_pydantic_errors_missing_fields(self):
        """Test handling errors with missing fields"""
        pydantic_errors = [
            {
                "loc": ["field"],
            },
        ]
        
        response = ValidationErrorResponse.from_pydantic_errors(pydantic_errors)
        
        assert response.errors[0].field == "field"
        assert response.errors[0].message == "Unknown error"
        assert response.errors[0].code == "validation_error"


class TestCreateListResponse:
    """Test create_list_response function"""
    
    def test_create_basic_list_response(self):
        """Test creating a basic list response"""
        items = [{"id": 1}, {"id": 2}]
        response = create_list_response(
            items=items,
            total=100,
            page=1,
            per_page=20,
        )
        
        assert response["success"] is True
        assert response["data"] == items
        assert response["meta"]["pagination"]["total"] == 100
        assert response["meta"]["pagination"]["page"] == 1
        assert response["meta"]["pagination"]["per_page"] == 20
        assert response["meta"]["pagination"]["total_pages"] == 5
        assert response["meta"]["pagination"]["has_next"] is True
        assert response["meta"]["pagination"]["has_prev"] is False
        assert response["message"] is None
    
    def test_create_list_response_with_message(self):
        """Test creating list response with custom message"""
        response = create_list_response(
            items=[],
            total=0,
            page=1,
            per_page=20,
            message="No items found",
        )
        
        assert response["message"] == "No items found"
    
    def test_list_response_first_page(self):
        """Test list response for first page"""
        response = create_list_response(
            items=[1, 2, 3],
            total=30,
            page=1,
            per_page=10,
        )
        
        assert response["meta"]["pagination"]["has_prev"] is False
        assert response["meta"]["pagination"]["has_next"] is True
    
    def test_list_response_last_page(self):
        """Test list response for last page"""
        response = create_list_response(
            items=[21, 22, 23],
            total=23,
            page=3,
            per_page=10,
        )
        
        assert response["meta"]["pagination"]["has_prev"] is True
        assert response["meta"]["pagination"]["has_next"] is False
        assert response["meta"]["pagination"]["total_pages"] == 3
    
    def test_list_response_middle_page(self):
        """Test list response for middle page"""
        response = create_list_response(
            items=[11, 12, 13],
            total=30,
            page=2,
            per_page=10,
        )
        
        assert response["meta"]["pagination"]["has_prev"] is True
        assert response["meta"]["pagination"]["has_next"] is True
    
    def test_list_response_empty_items(self):
        """Test list response with empty items"""
        response = create_list_response(
            items=[],
            total=0,
            page=1,
            per_page=20,
        )
        
        assert response["data"] == []
        assert response["meta"]["pagination"]["total"] == 0
        assert response["meta"]["pagination"]["total_pages"] == 1
        assert response["meta"]["pagination"]["has_next"] is False
        assert response["meta"]["pagination"]["has_prev"] is False
    
    def test_list_response_single_page(self):
        """Test list response when all items fit on one page"""
        response = create_list_response(
            items=[1, 2, 3],
            total=3,
            page=1,
            per_page=10,
        )
        
        assert response["meta"]["pagination"]["total_pages"] == 1
        assert response["meta"]["pagination"]["has_next"] is False
        assert response["meta"]["pagination"]["has_prev"] is False
    
    def test_list_response_exact_page_boundary(self):
        """Test list response when total is exact multiple of per_page"""
        response = create_list_response(
            items=[1, 2, 3, 4, 5],
            total=20,
            page=4,
            per_page=5,
        )
        
        assert response["meta"]["pagination"]["total_pages"] == 4
        assert response["meta"]["pagination"]["has_next"] is False


class TestCreateErrorResponse:
    """Test create_error_response function"""
    
    def test_create_basic_error_response(self):
        """Test creating a basic error response"""
        response = create_error_response(
            status_code=404,
            error="Not Found",
        )
        
        assert response.status_code == 404
        body = response.body.decode()
        import json
        content = json.loads(body)
        assert content["success"] is False
        assert content["error"] == "Not Found"
    
    def test_create_error_response_with_details(self):
        """Test creating error response with details"""
        details = [
            ErrorDetail(field="email", message="Invalid", code="invalid"),
            ErrorDetail(field="age", message="Too young", code="min_age"),
        ]
        
        response = create_error_response(
            status_code=400,
            error="Validation Failed",
            details=details,
        )
        
        body = response.body.decode()
        import json
        content = json.loads(body)
        assert content["error"] == "Validation Failed"
        assert "details" in content
        assert len(content["details"]) == 2
        assert content["details"][0]["field"] == "email"
    
    def test_create_error_response_with_request_id(self):
        """Test creating error response with request ID"""
        response = create_error_response(
            status_code=500,
            error="Internal Server Error",
            request_id="req-abc-123",
        )
        
        body = response.body.decode()
        import json
        content = json.loads(body)
        assert content["request_id"] == "req-abc-123"
    
    def test_create_error_response_with_all_fields(self):
        """Test creating error response with all optional fields"""
        details = [ErrorDetail(message="Something failed")]
        
        response = create_error_response(
            status_code=422,
            error="Unprocessable Entity",
            details=details,
            request_id="req-xyz-789",
        )
        
        assert response.status_code == 422
        body = response.body.decode()
        import json
        content = json.loads(body)
        assert content["success"] is False
        assert content["error"] == "Unprocessable Entity"
        assert "details" in content
        assert content["request_id"] == "req-xyz-789"
    
    def test_error_response_content_type(self):
        """Test that error response has correct content type"""
        response = create_error_response(
            status_code=400,
            error="Bad Request",
        )
        
        assert response.media_type == "application/json"
