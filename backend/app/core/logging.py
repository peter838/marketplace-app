"""Structured logging configuration."""
import json
import logging
import sys
import traceback
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import structlog

from app.core.config import settings


def setup_logging():
    """Configure structured logging."""
    logging.basicConfig(
        format="%(message)s",
        stream=sys.stdout,
        level=getattr(logging, settings.LOG_LEVEL),
    )
    
    shared_processors = [
        structlog.contextvars.merge_contextvars,
        structlog.processors.add_log_level,
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.filter_by_level,
    ]
    
    if settings.LOG_JSON:
        processors = shared_processors + [
            structlog.processors.format_exc_info,
            structlog.processors.dict_tracebacks,
            structlog.processors.JSONRenderer(),
        ]
    else:
        processors = shared_processors + [
            structlog.dev.ConsoleRenderer(),
        ]
    
    structlog.configure(
        processors=processors,
        context_class=dict,
        logger_factory=structlog.stdlib.LoggerFactory(),
        wrapper_class=structlog.stdlib.BoundLogger,
        cache_logger_on_first_use=True,
    )


def get_logger(name: str):
    """Get a structured logger."""
    return structlog.get_logger(name)


class RequestLogger:
    """Helper class for logging requests with context."""
    
    def __init__(self, logger, request_id: Optional[str] = None):
        self.logger = logger
        self.request_id = request_id
        self.start_time = datetime.now(timezone.utc)
    
    def _log(self, level: str, message: str, **kwargs):
        """Internal log method with context."""
        if self.request_id:
            kwargs["request_id"] = self.request_id
        log_method = getattr(self.logger, level)
        log_method(message, **kwargs)
    
    def info(self, message: str, **kwargs):
        """Log info message with context."""
        self._log("info", message, **kwargs)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with context."""
        self._log("warning", message, **kwargs)
    
    def error(self, message: str, **kwargs):
        """Log error message with context."""
        self._log("error", message, **kwargs)
    
    def debug(self, message: str, **kwargs):
        """Log debug message with context."""
        self._log("debug", message, **kwargs)
    
    def log_request(
        self,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
        user_agent: Optional[str] = None,
        client_ip: Optional[str] = None,
        user_id: Optional[str] = None,
        error: Optional[str] = None
    ):
        """Log HTTP request details."""
        log_data = {
            "method": method,
            "path": path,
            "status_code": status_code,
            "duration_ms": round(duration_ms, 2),
        }
        
        if user_agent:
            log_data["user_agent"] = user_agent
        if client_ip:
            log_data["client_ip"] = client_ip
        if user_id:
            log_data["user_id"] = user_id
        if error:
            log_data["error"] = error
        
        if error or status_code >= 500:
            self.error("Request failed" if error else "Server error", **log_data)
        elif status_code >= 400:
            self.warning("Client error", **log_data)
        else:
            self.info("Request completed", **log_data)
    
    def log_security_event(
        self,
        event_type: str,
        description: str,
        severity: str = "warning",
        **kwargs
    ):
        """Log security-related events."""
        log_data = {
            "event_type": event_type,
            "description": description,
            "severity": severity,
        }
        log_data.update(kwargs)
        
        if severity == "critical":
            self.error("Security alert", **log_data)
        elif severity == "high":
            self.warning("Security warning", **log_data)
        else:
            self.info("Security event", **log_data)


def log_exception(logger, exc: Exception, context: Optional[Dict[str, Any]] = None):
    """Log exception with full traceback."""
    error_info = {
        "error_type": type(exc).__name__,
        "error_message": str(exc),
        "traceback": traceback.format_exc(),
    }
    if context:
        error_info.update(context)
    
    logger.error("Unhandled exception", **error_info)
