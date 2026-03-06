"""
Audit logging system for tracking security-relevant events.
Logs to structured JSON for easy ingestion into SIEM systems.
"""
import json
import time
from datetime import datetime
from enum import Enum
from typing import Any, Optional
from functools import wraps

from app.core.logging import get_logger

logger = get_logger(__name__)


class AuditEventType(str, Enum):
    """Types of audit events."""
    # Authentication events
    LOGIN_ATTEMPT = "login_attempt"
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    TOKEN_REFRESH = "token_refresh"
    TOKEN_REVOKED = "token_revoked"
    
    # Authorization events
    ACCESS_DENIED = "access_denied"
    PERMISSION_GRANTED = "permission_granted"
    
    # Data modification events
    APP_CREATED = "app_created"
    APP_UPDATED = "app_updated"
    APP_DELETED = "app_deleted"
    APP_PUBLISHED = "app_published"
    APP_UNPUBLISHED = "app_unpublished"
    
    # Admin events
    ADMIN_ACTION = "admin_action"
    CONFIG_CHANGED = "config_changed"
    
    # Security events
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    API_KEY_ROTATED = "api_key_rotated"


class AuditLogger:
    """Structured audit logger for security events."""
    
    @staticmethod
    def log(
        event_type: AuditEventType,
        user_id: Optional[str] = None,
        ip_address: Optional[str] = None,
        user_agent: Optional[str] = None,
        resource_type: Optional[str] = None,
        resource_id: Optional[str] = None,
        action: Optional[str] = None,
        status: str = "success",
        details: Optional[dict[str, Any]] = None,
        request_id: Optional[str] = None,
    ) -> None:
        """
        Log an audit event.
        
        Args:
            event_type: Type of audit event
            user_id: ID of the user performing the action
            ip_address: Client IP address
            user_agent: Client user agent string
            resource_type: Type of resource being accessed/modified
            resource_id: ID of the resource
            action: Specific action performed
            status: success, failure, or warning
            details: Additional context-specific details
            request_id: Request correlation ID
        """
        event = {
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "event_type": event_type.value,
            "severity": AuditLogger._get_severity(event_type, status),
            "user_id": user_id,
            "ip_address": ip_address,
            "user_agent": user_agent,
            "resource": {
                "type": resource_type,
                "id": resource_id,
            } if resource_type else None,
            "action": action,
            "status": status,
            "details": details or {},
            "request_id": request_id,
            "version": "1.0",
        }
        
        # Remove None values
        event = {k: v for k, v in event.items() if v is not None}
        
        # Log with appropriate level
        log_message = f"AUDIT: {event_type.value}"
        if status == "failure":
            logger.error(log_message, extra={"audit_event": event})
        elif event_type in (AuditEventType.SUSPICIOUS_ACTIVITY, AuditEventType.RATE_LIMIT_EXCEEDED):
            logger.warning(log_message, extra={"audit_event": event})
        else:
            logger.info(log_message, extra={"audit_event": event})
    
    @staticmethod
    def _get_severity(event_type: AuditEventType, status: str) -> str:
        """Determine severity level for event."""
        if status == "failure" and event_type in (
            AuditEventType.LOGIN_FAILURE,
            AuditEventType.ACCESS_DENIED,
        ):
            return "high"
        elif event_type in (
            AuditEventType.SUSPICIOUS_ACTIVITY,
            AuditEventType.RATE_LIMIT_EXCEEDED,
        ):
            return "medium"
        elif event_type in (
            AuditEventType.APP_DELETED,
            AuditEventType.CONFIG_CHANGED,
        ):
            return "medium"
        return "low"


def audit_log(
    event_type: AuditEventType,
    resource_type: Optional[str] = None,
    extract_resource_id: Optional[callable] = None,
    extract_details: Optional[callable] = None,
):
    """
    Decorator to automatically log audit events for API endpoints.
    
    Args:
        event_type: Type of audit event
        resource_type: Type of resource being accessed
        extract_resource_id: Function to extract resource ID from request
        extract_details: Function to extract additional details from request
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Extract request from args (FastAPI injects it)
            request = kwargs.get('request')
            if not request and args:
                # Try to find request in positional args
                for arg in args:
                    if hasattr(arg, 'headers'):
                        request = arg
                        break
            
            # Get resource ID if extractor provided
            resource_id = None
            if extract_resource_id and request:
                try:
                    resource_id = extract_resource_id(request, kwargs)
                except Exception:
                    pass
            
            # Get additional details if extractor provided
            details = None
            if extract_details and request:
                try:
                    details = extract_details(request, kwargs)
                except Exception:
                    pass
            
            # Execute the function
            try:
                result = await func(*args, **kwargs)
                status = "success"
            except Exception as e:
                status = "failure"
                details = details or {}
                details["error"] = str(e)
                raise
            finally:
                # Log the audit event
                AuditLogger.log(
                    event_type=event_type,
                    resource_type=resource_type,
                    resource_id=resource_id,
                    status=status,
                    details=details,
                )
            
            return result
        return wrapper
    return decorator


# Convenience functions for common audit events
def log_login_attempt(
    user_id: Optional[str] = None,
    ip_address: Optional[str] = None,
    success: bool = False,
    reason: Optional[str] = None,
) -> None:
    """Log a login attempt."""
    AuditLogger.log(
        event_type=AuditEventType.LOGIN_SUCCESS if success else AuditEventType.LOGIN_FAILURE,
        user_id=user_id,
        ip_address=ip_address,
        status="success" if success else "failure",
        details={"reason": reason} if reason else None,
    )


def log_admin_action(
    user_id: str,
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    details: Optional[dict] = None,
    ip_address: Optional[str] = None,
) -> None:
    """Log an administrative action."""
    AuditLogger.log(
        event_type=AuditEventType.ADMIN_ACTION,
        user_id=user_id,
        ip_address=ip_address,
        resource_type=resource_type,
        resource_id=resource_id,
        action=action,
        details=details,
    )


def log_security_event(
    event_type: AuditEventType,
    ip_address: Optional[str] = None,
    details: Optional[dict] = None,
    user_id: Optional[str] = None,
) -> None:
    """Log a security-related event."""
    AuditLogger.log(
        event_type=event_type,
        user_id=user_id,
        ip_address=ip_address,
        status="warning",
        details=details,
    )
