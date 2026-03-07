"""
Tests for Structured Logging System
"""
import pytest
import time
from unittest.mock import Mock, patch

from app.core.structured_logging import (
    StructuredLogger,
    get_logger,
    set_correlation_id,
    get_correlation_id,
    set_request_id,
    get_request_id,
    set_trace_context,
    get_trace_context,
    set_user_id,
    get_user_id,
    clear_context,
    log_execution,
    PerformanceTimer,
    timer,
)


class TestStructuredLogger:
    """Test StructuredLogger."""
    
    def test_logger_creation(self):
        """Test creating a logger."""
        logger = get_logger("test.module")
        assert logger.name == "test.module"
    
    def test_logger_sanitizes_sensitive_data(self):
        """Test that sensitive data is redacted."""
        logger = StructuredLogger("test")
        
        sanitized = logger._sanitize_data({
            "username": "john",
            "password": "secret123",
            "api_key": "sk-12345",
            "nested": {
                "secret_token": "abc",
                "normal_field": "value",
            },
            "credit_card": "4111111111111111",
        })
        
        assert sanitized["username"] == "john"
        assert sanitized["password"] == "***REDACTED***"
        assert sanitized["api_key"] == "***REDACTED***"
        assert sanitized["nested"]["secret_token"] == "***REDACTED***"
        assert sanitized["nested"]["normal_field"] == "value"
        assert sanitized["credit_card"] == "***REDACTED***"
    
    def test_openapi_type_conversion(self):
        """Test OpenAPI to TypeScript type conversion."""
        # This test is for the generator, skipping here
        pass


class TestContextManagement:
    """Test logging context management."""
    
    def test_set_and_get_correlation_id(self):
        """Test setting and getting correlation ID."""
        cid = set_correlation_id("test-cid-123")
        assert cid == "test-cid-123"
        assert get_correlation_id() == "test-cid-123"
    
    def test_set_correlation_id_generates_if_none(self):
        """Test that correlation ID is generated if not provided."""
        cid = set_correlation_id()
        assert cid is not None
        assert len(cid) > 0
    
    def test_set_and_get_request_id(self):
        """Test setting and getting request ID."""
        rid = set_request_id("req-123")
        assert rid == "req-123"
        assert get_request_id() == "req-123"
    
    def test_set_and_get_trace_context(self):
        """Test setting and getting trace context."""
        set_trace_context("trace-123", "span-456")
        context = get_trace_context()
        
        assert context["trace_id"] == "trace-123"
        assert context["span_id"] == "span-456"
    
    def test_set_and_get_user_id(self):
        """Test setting and getting user ID."""
        set_user_id("user-123")
        assert get_user_id() == "user-123"
    
    def test_clear_context(self):
        """Test clearing all context."""
        set_correlation_id("cid")
        set_request_id("rid")
        set_user_id("uid")
        
        clear_context()
        
        assert get_correlation_id() == ""
        assert get_request_id() == ""
        assert get_user_id() is None


class TestLogExecutionDecorator:
    """Test log_execution decorator."""
    
    @pytest.mark.asyncio
    async def test_async_function_logging(self):
        """Test logging async function execution."""
        
        @log_execution(level="info")
        async def async_func(x, y):
            return x + y
        
        result = await async_func(1, 2)
        assert result == 3
    
    def test_sync_function_logging(self):
        """Test logging sync function execution."""
        
        @log_execution(level="info")
        def sync_func(x, y):
            return x * y
        
        result = sync_func(3, 4)
        assert result == 12
    
    @pytest.mark.asyncio
    async def test_error_logging(self):
        """Test that errors are logged."""
        
        @log_execution(level="info", log_errors=True)
        async def failing_func():
            raise ValueError("Test error")
        
        with pytest.raises(ValueError):
            await failing_func()


class TestPerformanceTimer:
    """Test PerformanceTimer."""
    
    def test_timer_context_manager(self):
        """Test timer as context manager."""
        with timer("test-operation") as t:
            time.sleep(0.01)
        
        assert t.elapsed_ms >= 10  # At least 10ms
    
    def test_timer_elapsed_during_execution(self):
        """Test getting elapsed time during execution."""
        with timer("test") as t:
            time.sleep(0.01)
            elapsed = t.elapsed_ms
        
        assert elapsed >= 10
    
    def test_timer_without_context_manager(self):
        """Test timer without context manager."""
        t = PerformanceTimer("test")
        
        with t:
            time.sleep(0.01)
        
        assert t.duration_ms is not None
        assert t.duration_ms >= 10
