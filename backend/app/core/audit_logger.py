"""
Comprehensive Audit Logging

Tracks security events, data changes, and user actions for compliance.
"""
import json
import hashlib
from enum import Enum
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, asdict
from datetime import datetime
from contextvars import ContextVar
import logging
import asyncio


class AuditEventType(Enum):
    """Types of audit events."""
    # Authentication events
    LOGIN_SUCCESS = "login_success"
    LOGIN_FAILURE = "login_failure"
    LOGOUT = "logout"
    TOKEN_REFRESH = "token_refresh"
    PASSWORD_CHANGE = "password_change"
    MFA_ENABLED = "mfa_enabled"
    MFA_DISABLED = "mfa_disabled"
    
    # Authorization events
    ACCESS_DENIED = "access_denied"
    PERMISSION_GRANTED = "permission_granted"
    PERMISSION_REVOKED = "permission_revoked"
    ROLE_ASSIGNED = "role_assigned"
    ROLE_REMOVED = "role_removed"
    
    # Data access events
    DATA_READ = "data_read"
    DATA_CREATED = "data_created"
    DATA_UPDATED = "data_updated"
    DATA_DELETED = "data_deleted"
    DATA_EXPORTED = "data_exported"
    DATA_IMPORTED = "data_imported"
    
    # Security events
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    IP_BLOCKED = "ip_blocked"
    IP_UNBLOCKED = "ip_unblocked"
    API_KEY_CREATED = "api_key_created"
    API_KEY_REVOKED = "api_key_revoked"
    
    # Admin events
    CONFIG_CHANGED = "config_changed"
    FEATURE_FLAG_CHANGED = "feature_flag_changed"
    USER_SUSPENDED = "user_suspended"
    USER_REINSTATED = "user_reinstated"
    
    # System events
    BACKUP_CREATED = "backup_created"
    BACKUP_RESTORED = "backup_restored"
    MIGRATION_APPLIED = "migration_applied"


class AuditSeverity(Enum):
    """Severity levels for audit events."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class AuditEvent:
    """Represents an audit event."""
    event_type: AuditEventType
    severity: AuditSeverity
    timestamp: datetime
    user_id: Optional[str] = None
    user_email: Optional[str] = None
    ip_address: Optional[str] = None
    user_agent: Optional[str] = None
    resource_type: Optional[str] = None
    resource_id: Optional[str] = None
    action: Optional[str] = None
    old_value: Optional[Any] = None
    new_value: Optional[Any] = None
    metadata: Dict[str, Any] = None
    request_id: Optional[str] = None
    session_id: Optional[str] = None
    success: bool = True
    error_message: Optional[str] = None
    
    def __post_init__(self):
        if self.metadata is None:
            self.metadata = {}
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "event_type": self.event_type.value,
            "severity": self.severity.value,
            "timestamp": self.timestamp.isoformat(),
            "user_id": self.user_id,
            "user_email": self.user_email,
            "ip_address": self.ip_address,
            "user_agent": self.user_agent,
            "resource_type": self.resource_type,
            "resource_id": self.resource_id,
            "action": self.action,
            "old_value": self._serialize_value(self.old_value),
            "new_value": self._serialize_value(self.new_value),
            "metadata": self.metadata,
            "request_id": self.request_id,
            "session_id": self.session_id,
            "success": self.success,
            "error_message": self.error_message,
        }
    
    def _serialize_value(self, value: Any) -> Any:
        """Serialize a value for JSON."""
        if value is None:
            return None
        if isinstance(value, (str, int, float, bool)):
            return value
        if isinstance(value, datetime):
            return value.isoformat()
        if isinstance(value, (dict, list)):
            return value
        return str(value)
    
    def compute_hash(self) -> str:
        """Compute a hash of the event for integrity verification."""
        data = json.dumps(self.to_dict(), sort_keys=True)
        return hashlib.sha256(data.encode()).hexdigest()


# Context variable for request context
audit_context: ContextVar[Dict[str, Any]] = ContextVar('audit_context', default={})


class AuditLogger:
    """Comprehensive audit logging system."""
    
    def __init__(self):
        self._handlers: List[Callable[[AuditEvent], None]] = []
        self._buffer: List[AuditEvent] = []
        self._buffer_size = 100
        self._lock = asyncio.Lock()
        self._logger = logging.getLogger("audit")
    
    def add_handler(self, handler: Callable[[AuditEvent], None]) -> None:
        """Add a handler for audit events."""
        self._handlers.append(handler)
    
    def set_context(self, **kwargs) -> None:
        """Set context for subsequent audit events."""
        audit_context.set(kwargs)
    
    def clear_context(self) -> None:
        """Clear audit context."""
        audit_context.set({})
    
    async def log(self, event: AuditEvent) -> None:
        """Log an audit event."""
        # Merge with context
        ctx = audit_context.get()
        if not event.user_id and ctx.get('user_id'):
            event.user_id = ctx.get('user_id')
        if not event.ip_address and ctx.get('ip_address'):
            event.ip_address = ctx.get('ip_address')
        if not event.request_id and ctx.get('request_id'):
            event.request_id = ctx.get('request_id')
        
        # Add to buffer
        async with self._lock:
            self._buffer.append(event)
            
            # Flush if buffer is full
            if len(self._buffer) >= self._buffer_size:
                await self._flush()
        
        # Call handlers
        for handler in self._handlers:
            try:
                handler(event)
            except Exception as e:
                self._logger.error(f"Audit handler error: {e}")
        
        # Log to standard logger
        self._logger.info(
            f"AUDIT: {event.event_type.value} - {event.resource_type}:{event.resource_id} - User:{event.user_id}"
        )
    
    async def log_auth(
        self,
        event_type: AuditEventType,
        user_id: Optional[str] = None,
        user_email: Optional[str] = None,
        ip_address: Optional[str] = None,
        success: bool = True,
        error_message: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log an authentication event."""
        event = AuditEvent(
            event_type=event_type,
            severity=AuditSeverity.WARNING if not success else AuditSeverity.INFO,
            timestamp=datetime.utcnow(),
            user_id=user_id,
            user_email=user_email,
            ip_address=ip_address,
            success=success,
            error_message=error_message,
            metadata=metadata or {}
        )
        await self.log(event)
    
    async def log_data_access(
        self,
        event_type: AuditEventType,
        resource_type: str,
        resource_id: str,
        user_id: Optional[str] = None,
        old_value: Optional[Any] = None,
        new_value: Optional[Any] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a data access event."""
        severity = AuditSeverity.INFO
        if event_type in (AuditEventType.DATA_DELETED, AuditEventType.DATA_EXPORTED):
            severity = AuditSeverity.WARNING
        
        event = AuditEvent(
            event_type=event_type,
            severity=severity,
            timestamp=datetime.utcnow(),
            user_id=user_id,
            resource_type=resource_type,
            resource_id=resource_id,
            old_value=old_value,
            new_value=new_value,
            metadata=metadata or {}
        )
        await self.log(event)
    
    async def log_security(
        self,
        event_type: AuditEventType,
        severity: AuditSeverity,
        ip_address: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """Log a security event."""
        event = AuditEvent(
            event_type=event_type,
            severity=severity,
            timestamp=datetime.utcnow(),
            ip_address=ip_address,
            user_id=user_id,
            metadata=metadata or {}
        )
        await self.log(event)
    
    async def _flush(self) -> None:
        """Flush buffer to persistent storage."""
        if not self._buffer:
            return
        
        events = self._buffer[:]
        self._buffer.clear()
        
        # In production, this would write to database or external service
        # For now, just log
        for event in events:
            self._logger.info(f"AUDIT_FLUSH: {event.to_dict()}")
    
    async def flush(self) -> None:
        """Public method to flush buffer."""
        async with self._lock:
            await self._flush()
    
    def get_recent_events(
        self,
        event_type: Optional[AuditEventType] = None,
        user_id: Optional[str] = None,
        resource_type: Optional[str] = None,
        limit: int = 100
    ) -> List[AuditEvent]:
        """Get recent audit events (from buffer only)."""
        events = list(self._buffer)
        
        if event_type:
            events = [e for e in events if e.event_type == event_type]
        if user_id:
            events = [e for e in events if e.user_id == user_id]
        if resource_type:
            events = [e for e in events if e.resource_type == resource_type]
        
        events.sort(key=lambda e: e.timestamp, reverse=True)
        return events[:limit]


# Global audit logger instance
audit_logger = AuditLogger()


# Convenience functions for common audit events
async def log_login_success(user_id: str, user_email: str, ip_address: str) -> None:
    """Log successful login."""
    await audit_logger.log_auth(
        AuditEventType.LOGIN_SUCCESS,
        user_id=user_id,
        user_email=user_email,
        ip_address=ip_address,
        success=True
    )


async def log_login_failure(user_email: str, ip_address: str, reason: str) -> None:
    """Log failed login."""
    await audit_logger.log_auth(
        AuditEventType.LOGIN_FAILURE,
        user_email=user_email,
        ip_address=ip_address,
        success=False,
        error_message=reason
    )


async def log_data_created(
    resource_type: str,
    resource_id: str,
    user_id: str,
    data: Dict[str, Any]
) -> None:
    """Log data creation."""
    await audit_logger.log_data_access(
        AuditEventType.DATA_CREATED,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        new_value=data
    )


async def log_data_updated(
    resource_type: str,
    resource_id: str,
    user_id: str,
    old_data: Dict[str, Any],
    new_data: Dict[str, Any]
) -> None:
    """Log data update."""
    await audit_logger.log_data_access(
        AuditEventType.DATA_UPDATED,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        old_value=old_data,
        new_value=new_data
    )


async def log_data_deleted(
    resource_type: str,
    resource_id: str,
    user_id: str,
    data: Dict[str, Any]
) -> None:
    """Log data deletion."""
    await audit_logger.log_data_access(
        AuditEventType.DATA_DELETED,
        resource_type=resource_type,
        resource_id=resource_id,
        user_id=user_id,
        old_value=data
    )


async def log_security_event(
    event_type: AuditEventType,
    severity: AuditSeverity,
    ip_address: str,
    metadata: Optional[Dict[str, Any]] = None
) -> None:
    """Log security event."""
    await audit_logger.log_security(
        event_type=event_type,
        severity=severity,
        ip_address=ip_address,
        metadata=metadata
    )
