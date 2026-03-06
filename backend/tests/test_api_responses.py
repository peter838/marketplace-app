"""
Tests for API response utilities.
"""
import pytest
from fastapi import status

from app.core.api_responses import (
    ErrorCode,
    APIError,
    APIResponse,
    APIException,
    ValidationException,
    NotFoundException,
    UnauthorizedException,
    ForbiddenException,
    RateLimitException,
    FileUploadException,
    success_response,
    error_response,
    paginated_response,
)


class TestErrorCode:
    """Test error code enum."""
    
    def test_error_code_values(self):
        assert ErrorCode.UNKNOWN_ERROR.value == "UNKNOWN_ERROR"
        assert ErrorCode.VALIDATION_ERROR.value == "VALIDATION_ERROR"
        assert ErrorCode.NOT_FOUND.value == "NOT_FOUND"
    
    def test_all_error_codes(self):
        codes = list(ErrorCode)
        assert len(codes) >= 10  # Should have many error codes


class TestAPIError:
    """Test API error structure."""
    
    def test_basic_error(self):
        error = APIError(
            code="TEST_ERROR",
            message="Something went wrong",
        )
        assert error.code == "TEST_ERROR"
        assert error.message == "Something went wrong"
        assert error.details is None
    
    def test_error_with_details(self):
        error = APIError(
            code="VALIDATION_ERROR",
            message="Validation failed",
            details={"field": "email", "reason": "invalid"},
        )
        result = error.to_dict()
        assert result["code"] == "VALIDATION_ERROR"
        assert result["details"]["field"] == "email"
    
    def test_error_with_field_errors(self):
        error = APIError(
            code="VALIDATION_ERROR",
            message="Validation failed",
            field_errors={
                "email": ["Invalid email format"],
                "password": ["Too short", "Must contain number"],
            },
        )
        result = error.to_dict()
        assert "field_errors" in result
        assert len(result["field_errors"]["password"]) == 2


class TestAPIResponse:
    """Test API response structure."""
    
    def test_success_response(self):
        response = APIResponse(success=True, data={"id": 1})
        result = response.to_dict()
        assert result["success"] is True
        assert result["data"]["id"] == 1
    
    def test_error_response(self):
        error = APIError(code="ERROR", message="Failed")
        response = APIResponse(success=False, error=error)
        result = response.to_dict()
        assert result["success"] is False
        assert result["error"]["code"] == "ERROR"
    
    def test_response_with_meta(self):
        response = APIResponse(
            success=True,
            data=[],
            meta={"total": 100},
        )
        result = response.to_dict()
        assert result["meta"]["total"] == 100


class TestAPIException:
    """Test custom API exceptions."""
    
    def test_basic_exception(self):
        exc = APIException(
            status_code=status.HTTP_400_BAD_REQUEST,
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Bad request",
        )
        assert exc.status_code == 400
        assert exc.error_code == ErrorCode.VALIDATION_ERROR
    
    def test_exception_with_headers(self):
        exc = APIException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            error_code=ErrorCode.UNAUTHORIZED,
            message="Unauthorized",
            headers={"WWW-Authenticate": "Bearer"},
        )
        assert exc.headers["WWW-Authenticate"] == "Bearer"


class TestValidationException:
    """Test validation exception."""
    
    def test_basic_validation_error(self):
        exc = ValidationException(message="Invalid input")
        assert exc.status_code == 422
        assert exc.error_code == ErrorCode.VALIDATION_ERROR
    
    def test_validation_with_field_errors(self):
        exc = ValidationException(
            message="Validation failed",
            field_errors={"email": ["Invalid format"]},
        )
        assert "email" in exc.field_errors


class TestNotFoundException:
    """Test not found exception."""
    
    def test_generic_not_found(self):
        exc = NotFoundException()
        assert exc.status_code == 404
        assert "Resource not found" in exc.detail["detail"]["message"]
    
    def test_specific_not_found(self):
        exc = NotFoundException(resource_type="App", resource_id="my-app")
        assert "App 'my-app' not found" in str(exc.detail)


class TestUnauthorizedException:
    """Test unauthorized exception."""
    
    def test_default_message(self):
        exc = UnauthorizedException()
        assert exc.status_code == 401
        assert "Authentication required" in str(exc.detail)
    
    def test_custom_message(self):
        exc = UnauthorizedException(message="Token expired")
        assert "Token expired" in str(exc.detail)


class TestForbiddenException:
    """Test forbidden exception."""
    
    def test_default_message(self):
        exc = ForbiddenException()
        assert exc.status_code == 403
        assert "Permission denied" in str(exc.detail)


class TestRateLimitException:
    """Test rate limit exception."""
    
    def test_basic_rate_limit(self):
        exc = RateLimitException()
        assert exc.status_code == 429
        assert "Rate limit exceeded" in str(exc.detail)
    
    def test_rate_limit_with_retry(self):
        exc = RateLimitException(retry_after=60)
        assert exc.headers["Retry-After"] == "60"


class TestFileUploadException:
    """Test file upload exception."""
    
    def test_invalid_file_type(self):
        exc = FileUploadException(message="Invalid file type")
        assert exc.status_code == 400
        assert exc.error_code == ErrorCode.INVALID_FILE_TYPE
    
    def test_file_too_large(self):
        exc = FileUploadException(
            message="File too large",
            error_code=ErrorCode.FILE_TOO_LARGE,
            details={"max_size": "10MB"},
        )
        assert exc.error_code == ErrorCode.FILE_TOO_LARGE


class TestHelperFunctions:
    """Test response helper functions."""
    
    def test_success_response(self):
        result = success_response(data={"id": 1})
        assert result["success"] is True
        assert result["data"]["id"] == 1
    
    def test_success_with_meta(self):
        result = success_response(
            data=[],
            meta={"total": 100},
        )
        assert result["meta"]["total"] == 100
    
    def test_error_response(self):
        result = error_response(
            error_code=ErrorCode.NOT_FOUND,
            message="Item not found",
        )
        assert result["success"] is False
        assert result["error"]["code"] == "NOT_FOUND"
    
    def test_error_with_details(self):
        result = error_response(
            error_code=ErrorCode.VALIDATION_ERROR,
            message="Validation failed",
            details={"field": "email"},
        )
        assert result["error"]["details"]["field"] == "email"
    
    def test_paginated_response(self):
        items = [{"id": 1}, {"id": 2}]
        result = paginated_response(
            items=items,
            total=100,
            page=1,
            per_page=10,
        )
        assert result["success"] is True
        assert len(result["data"]) == 2
        assert result["meta"]["pagination"]["total"] == 100
        assert result["meta"]["pagination"]["pages"] == 10
        assert result["meta"]["pagination"]["has_next"] is True
        assert result["meta"]["pagination"]["has_prev"] is False
    
    def test_paginated_last_page(self):
        items = [{"id": 1}]
        result = paginated_response(
            items=items,
            total=21,
            page=3,
            per_page=10,
        )
        assert result["meta"]["pagination"]["has_next"] is False
        assert result["meta"]["pagination"]["has_prev"] is True
