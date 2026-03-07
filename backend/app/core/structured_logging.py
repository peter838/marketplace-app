"""
Structured Logging with Correlation IDs

Provides JSON-structured logging with request correlation and distributed tracing support.
"""
import functools
import json
import sys
import time
import traceback
import uuid
from contextvars import ContextVar
from dataclasses import asdict, dataclass, field
from typing import Any, Callable, Dict, List, Optional, Union

import structlog

from app.core.config import settings

# Context variables for correlation
correlation_id_var: ContextVar[str] = ContextVar("correlation_id", default="")
request_id_var: ContextVar[str] = ContextVar("request_id", default="")
trace_id_var: ContextVar[str] = ContextVar("trace_id", default="")
span_id_var: ContextVar[str] = ContextVar("span_id", default="")
user_id_var: ContextVar[Optional[str]] = ContextVar("user_id", default=None)


@dataclass
class LogContext:
    """Log context data."""
    correlation_id: str = ""
    request_id: str = ""
    trace_id: str = ""
    span_id: str = ""
    user_id: Optional[str] = None
    service_name: str = "marketplace-api"
    environment: str = field(default_factory=lambda: settings.ENVIRONMENT)
    version: str = field(default_factory=lambda: settings.VERSION)


class StructuredLogger:
    """Structured logger with correlation support."""
    
    def __init__(self, name: str):
        self.name = name
        self._logger = structlog.get_logger(name)
    
    def _get_context(self) -> Dict[str, Any]:
        """Get current logging context."""
        return {
            "correlation_id": correlation_id_var.get() or self._generate_id(),
            "request_id": request_id_var.get(),
            "trace_id": trace_id_var.get(),
            "span_id": span_id_var.get(),
            "user_id": user_id_var.get(),
            "service": "marketplace-api",
            "environment": settings.ENVIRONMENT,
            "version": settings.VERSION,
            "logger": self.name,
        }
    
    def _generate_id(self) -> str:
        """Generate a short unique ID."""
        return uuid.uuid4().hex[:16]
    
    def _log(
        self,
        level: str,
        message: str,
        extra: Optional[Dict[str, Any]] = None,
        exc_info: bool = False
    ) -> None:
        """Internal log method."""
        context = self._get_context()
        
        if extra:
            # Sanitize extra data
            context.update(self._sanitize_data(extra))
        
        # Add timestamp
        context["timestamp"] = time.time()
        context["level"] = level.upper()
        context["message"] = message
        
        if exc_info and sys.exc_info()[0]:
            context["exception"] = traceback.format_exc()
        
        # Log based on level
        log_method = getattr(self._logger, level.lower())
        log_method(message, **context)
    
    def _sanitize_data(self, data: Dict[str, Any]) -> Dict[str, Any]:
        """Sanitize sensitive data from logs."""
        sensitive_keys = {
            "password", "secret", "token", "api_key", "apikey",
            "authorization", "auth", "credit_card", "cvv", "ssn"
        }
        
        sanitized = {}
        for key, value in data.items():
            key_lower = key.lower()
            if any(sensitive in key_lower for sensitive in sensitive_keys):
                sanitized[key] = "***REDACTED***"
            elif isinstance(value, dict):
                sanitized[key] = self._sanitize_data(value)
            elif isinstance(value, list):
                sanitized[key] = [
                    self._sanitize_data(item) if isinstance(item, dict) else item
                    for item in value
                ]
            else:
                sanitized[key] = value
        
        return sanitized
    
    def debug(self, message: str, **extra) -> None:
        """Log debug message."""
        self._log("debug", message, extra)
    
    def info(self, message: str, **extra) -> None:
        """Log info message."""
        self._log("info", message, extra)
    
    def warning(self, message: str, **extra) -> None:
        """Log warning message."""
        self._log("warning", message, extra)
    
    def error(self, message: str, **extra) -> None:
        """Log error message."""
        self._log("error", message, extra, exc_info=True)
    
    def critical(self, message: str, **extra) -> None:
        """Log critical message."""
        self._log("critical", message, extra, exc_info=True)
    
    def bind(self, **kwargs) -> "StructuredLogger":
        """Create a new logger with bound context."""
        new_logger = StructuredLogger(self.name)
        # Store bound context
        new_logger._bound_context = kwargs
        return new_logger


def get_logger(name: str) -> StructuredLogger:
    """Get a structured logger."""
    return StructuredLogger(name)


# Context management functions
def set_correlation_id(correlation_id: Optional[str] = None) -> str:
    """Set correlation ID for current context."""
    cid = correlation_id or uuid.uuid4().hex
    correlation_id_var.set(cid)
    return cid


def get_correlation_id() -> str:
    """Get current correlation ID."""
    return correlation_id_var.get()


def set_request_id(request_id: Optional[str] = None) -> str:
    """Set request ID for current context."""
    rid = request_id or uuid.uuid4().hex[:16]
    request_id_var.set(rid)
    return rid


def get_request_id() -> str:
    """Get current request ID."""
    return request_id_var.get()


def set_trace_context(trace_id: Optional[str] = None, span_id: Optional[str] = None) -> None:
    """Set distributed tracing context."""
    if trace_id:
        trace_id_var.set(trace_id)
    if span_id:
        span_id_var.set(span_id)


def get_trace_context() -> Dict[str, str]:
    """Get current trace context."""
    return {
        "trace_id": trace_id_var.get(),
        "span_id": span_id_var.get(),
    }


def set_user_id(user_id: Optional[str]) -> None:
    """Set user ID for current context."""
    user_id_var.set(user_id)


def get_user_id() -> Optional[str]:
    """Get current user ID."""
    return user_id_var.get()


def clear_context() -> None:
    """Clear all logging context."""
    correlation_id_var.set("")
    request_id_var.set("")
    trace_id_var.set("")
    span_id_var.set("")
    user_id_var.set(None)


# Decorator for automatic logging
def log_execution(
    level: str = "info",
    log_args: bool = False,
    log_result: bool = False,
    log_errors: bool = True
):
    """Decorator to log function execution."""
    def decorator(func: Callable) -> Callable:
        logger = get_logger(func.__module__)
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            start_time = time.time()
            function_name = f"{func.__module__}.{func.__name__}"
            
            log_data = {
                "function": function_name,
                "execution_type": "async",
            }
            
            if log_args:
                log_data["args_count"] = len(args)
                log_data["kwargs_keys"] = list(kwargs.keys())
            
            try:
                result = await func(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                
                log_data["duration_ms"] = round(duration_ms, 2)
                log_data["status"] = "success"
                
                if log_result:
                    log_data["result_type"] = type(result).__name__
                
                getattr(logger, level)(f"Function executed: {function_name}", **log_data)
                
                return result
            
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                log_data["duration_ms"] = round(duration_ms, 2)
                log_data["status"] = "error"
                log_data["error_type"] = type(e).__name__
                log_data["error_message"] = str(e)
                
                if log_errors:
                    logger.error(f"Function failed: {function_name}", **log_data)
                
                raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            start_time = time.time()
            function_name = f"{func.__module__}.{func.__name__}"
            
            log_data = {
                "function": function_name,
                "execution_type": "sync",
            }
            
            if log_args:
                log_data["args_count"] = len(args)
                log_data["kwargs_keys"] = list(kwargs.keys())
            
            try:
                result = func(*args, **kwargs)
                duration_ms = (time.time() - start_time) * 1000
                
                log_data["duration_ms"] = round(duration_ms, 2)
                log_data["status"] = "success"
                
                if log_result:
                    log_data["result_type"] = type(result).__name__
                
                getattr(logger, level)(f"Function executed: {function_name}", **log_data)
                
                return result
            
            except Exception as e:
                duration_ms = (time.time() - start_time) * 1000
                log_data["duration_ms"] = round(duration_ms, 2)
                log_data["status"] = "error"
                log_data["error_type"] = type(e).__name__
                log_data["error_message"] = str(e)
                
                if log_errors:
                    logger.error(f"Function failed: {function_name}", **log_data)
                
                raise
        
        return async_wrapper if func.__code__.co_flags & 0x80 else sync_wrapper
    return decorator


# Performance logging
class PerformanceTimer:
    """Context manager for timing operations."""
    
    def __init__(self, name: str, logger: Optional[StructuredLogger] = None):
        self.name = name
        self.logger = logger or get_logger("performance")
        self.start_time: Optional[float] = None
        self.duration_ms: Optional[float] = None
    
    def __enter__(self) -> "PerformanceTimer":
        self.start_time = time.time()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self.duration_ms = (time.time() - self.start_time) * 1000
        
        log_data = {
            "operation": self.name,
            "duration_ms": round(self.duration_ms, 2),
        }
        
        if exc_type:
            log_data["status"] = "error"
            log_data["error_type"] = exc_type.__name__
            self.logger.error(f"Operation failed: {self.name}", **log_data)
        else:
            log_data["status"] = "success"
            self.logger.info(f"Operation completed: {self.name}", **log_data)
    
    @property
    def elapsed_ms(self) -> float:
        """Get elapsed time in milliseconds."""
        if self.duration_ms is not None:
            return self.duration_ms
        if self.start_time:
            return (time.time() - self.start_time) * 1000
        return 0


def timer(name: str, logger: Optional[StructuredLogger] = None):
    """Get a performance timer."""
    return PerformanceTimer(name, logger)
