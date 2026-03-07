"""Tests for audit logging system."""
import pytest
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock

from app.core.audit_logger import (
    AuditEventType,
    AuditSeverity,
    AuditEvent,
    AuditLogger,
    audit_logger,
    log_login_success,
    log_login_failure,
    log_data_created,
    log_data_updated,
    log_data_deleted,
    log_security_event,
)


class TestAuditEventType:
    """Test AuditEventType enum."""
    
    def test_event_types_exist(self):
        """Test that all expected event types exist."""
        assert AuditEventType.LOGIN_SUCCESS.value == "login_success"
        assert AuditEventType.LOGIN_FAILURE.value == "login_failure"
        assert AuditEventType.DATA_CREATED.value == "data_created"
        assert AuditEventType.DATA_UPDATED.value == "data_updated"
        assert AuditEventType.DATA_DELETED.value == "data_deleted"
        assert AuditEventType.ACCESS_DENIED.value == "access_denied"


class TestAuditSeverity:
    """Test AuditSeverity enum."""
    
    def test_severity_levels(self):
        """Test severity level values."""
        assert AuditSeverity.INFO.value == "info"
        assert AuditSeverity.WARNING.value == "warning"
        assert AuditSeverity.ERROR.value == "error"
        assert AuditSeverity.CRITICAL.value == "critical"


class TestAuditEvent:
    """Test AuditEvent dataclass."""
    
    def test_event_creation(self):
        """Test creating an audit event."""
        event = AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            severity=AuditSeverity.INFO,
            timestamp=datetime.utcnow(),
            user_id="user123",
            ip_address="192.168.1.1"
        )
        
        assert event.event_type == AuditEventType.LOGIN_SUCCESS
        assert event.severity == AuditSeverity.INFO
        assert event.user_id == "user123"
        assert event.success is True
    
    def test_event_defaults(self):
        """Test audit event default values."""
        event = AuditEvent(
            event_type=AuditEventType.LOGOUT,
            severity=AuditSeverity.INFO,
            timestamp=datetime.utcnow()
        )
        
        assert event.metadata == {}
        assert event.success is True
        assert event.user_id is None
    
    def test_event_to_dict(self):
        """Test converting event to dictionary."""
        now = datetime.utcnow()
        event = AuditEvent(
            event_type=AuditEventType.DATA_CREATED,
            severity=AuditSeverity.INFO,
            timestamp=now,
            user_id="user123",
            resource_type="app",
            resource_id="app456"
        )
        
        event_dict = event.to_dict()
        
        assert event_dict["event_type"] == "data_created"
        assert event_dict["severity"] == "info"
        assert event_dict["user_id"] == "user123"
        assert event_dict["resource_type"] == "app"
        assert event_dict["timestamp"] == now.isoformat()
    
    def test_event_serialization(self):
        """Test event value serialization."""
        event = AuditEvent(
            event_type=AuditEventType.DATA_UPDATED,
            severity=AuditSeverity.INFO,
            timestamp=datetime.utcnow(),
            old_value={"name": "old"},
            new_value={"name": "new"}
        )
        
        event_dict = event.to_dict()
        assert event_dict["old_value"] == {"name": "old"}
        assert event_dict["new_value"] == {"name": "new"}
    
    def test_event_compute_hash(self):
        """Test event hash computation."""
        event = AuditEvent(
            event_type=AuditEventType.LOGIN_SUCCESS,
            severity=AuditSeverity.INFO,
            timestamp=datetime.utcnow(),
            user_id="user123"
        )
        
        hash1 = event.compute_hash()
        hash2 = event.compute_hash()
        
        assert isinstance(hash1, str)
        assert len(hash1) == 64  # SHA-256 hex
        assert hash1 == hash2  # Deterministic


class TestAuditLogger:
    """Test AuditLogger class."""
    
    @pytest.fixture
    def logger(self):
        """Create a fresh audit logger."""
        return AuditLogger()
    
    @pytest.mark.asyncio
    async def test_log_auth_success(self, logger):
        """Test logging successful authentication."""
        await logger.log_auth(
            AuditEventType.LOGIN_SUCCESS,
            user_id="user123",
            user_email="test@example.com",
            ip_address="192.168.1.1"
        )
        
        events = logger.get_recent_events()
        assert len(events) == 1
        assert events[0].event_type == AuditEventType.LOGIN_SUCCESS
        assert events[0].user_id == "user123"
    
    @pytest.mark.asyncio
    async def test_log_auth_failure(self, logger):
        """Test logging failed authentication."""
        await logger.log_auth(
            AuditEventType.LOGIN_FAILURE,
            user_email="test@example.com",
            ip_address="192.168.1.1",
            success=False,
            error_message="Invalid password"
        )
        
        events = logger.get_recent_events()
        assert len(events) == 1
        assert events[0].success is False
        assert events[0].error_message == "Invalid password"
    
    @pytest.mark.asyncio
    async def test_log_data_access(self, logger):
        """Test logging data access."""
        await logger.log_data_access(
            AuditEventType.DATA_CREATED,
            resource_type="app",
            resource_id="app123",
            user_id="user456",
            new_value={"name": "Test App"}
        )
        
        events = logger.get_recent_events()
        assert len(events) == 1
        assert events[0].resource_type == "app"
        assert events[0].new_value == {"name": "Test App"}
    
    @pytest.mark.asyncio
    async def test_log_security(self, logger):
        """Test logging security events."""
        await logger.log_security(
            AuditEventType.RATE_LIMIT_EXCEEDED,
            AuditSeverity.WARNING,
            ip_address="192.168.1.1",
            metadata={"endpoint": "/api/login"}
        )
        
        events = logger.get_recent_events()
        assert len(events) == 1
        assert events[0].severity == AuditSeverity.WARNING
        assert events[0].metadata["endpoint"] == "/api/login"
    
    @pytest.mark.asyncio
    async def test_context_propagation(self, logger):
        """Test context propagation in logging."""
        logger.set_context(user_id="user123", ip_address="192.168.1.1")
        
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS)
        
        events = logger.get_recent_events()
        assert events[0].user_id == "user123"
        assert events[0].ip_address == "192.168.1.1"
    
    def test_set_context(self, logger):
        """Test setting context."""
        logger.set_context(user_id="user123", session_id="sess456")
        
        # Context is stored in ContextVar, just verify no error
        assert True
    
    def test_clear_context(self, logger):
        """Test clearing context."""
        logger.set_context(user_id="user123")
        logger.clear_context()
        
        # Context is cleared in ContextVar, just verify no error
        assert True
    
    @pytest.mark.asyncio
    async def test_get_recent_events(self, logger):
        """Test getting recent events."""
        # Add multiple events
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS, user_id="user1")
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS, user_id="user2")
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS, user_id="user3")
        
        events = logger.get_recent_events(limit=2)
        assert len(events) == 2
    
    @pytest.mark.asyncio
    async def test_get_recent_events_filtered(self, logger):
        """Test getting recent events with filter."""
        # Add different event types
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS, user_id="user1")
        await logger.log_auth(AuditEventType.LOGOUT, user_id="user2")
        await logger.log_auth(AuditEventType.LOGIN_SUCCESS, user_id="user3")
        
        events = logger.get_recent_events(
            event_type=AuditEventType.LOGIN_SUCCESS
        )
        assert len(events) == 2


class TestConvenienceFunctions:
    """Test convenience logging functions."""
    
    @pytest.mark.asyncio
    async def test_log_login_success(self):
        """Test log_login_success convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_auth = AsyncMock()
            await log_login_success("user123", "test@example.com", "192.168.1.1")
            
            mock_logger.log_auth.assert_called_once()
            call_args = mock_logger.log_auth.call_args
            assert call_args[0][0] == AuditEventType.LOGIN_SUCCESS
            assert call_args[1]["user_id"] == "user123"
    
    @pytest.mark.asyncio
    async def test_log_login_failure(self):
        """Test log_login_failure convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_auth = AsyncMock()
            await log_login_failure("test@example.com", "192.168.1.1", "Invalid credentials")
            
            mock_logger.log_auth.assert_called_once()
            call_args = mock_logger.log_auth.call_args
            assert call_args[1]["error_message"] == "Invalid credentials"
    
    @pytest.mark.asyncio
    async def test_log_data_created(self):
        """Test log_data_created convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_data_access = AsyncMock()
            data = {"name": "Test App"}
            await log_data_created("app", "app123", "user456", data)
            
            mock_logger.log_data_access.assert_called_once()
            call_args = mock_logger.log_data_access.call_args
            assert call_args[0][0] == AuditEventType.DATA_CREATED
            assert call_args[1]["new_value"] == data
    
    @pytest.mark.asyncio
    async def test_log_data_updated(self):
        """Test log_data_updated convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_data_access = AsyncMock()
            old_data = {"name": "Old Name"}
            new_data = {"name": "New Name"}
            await log_data_updated("app", "app123", "user456", old_data, new_data)
            
            call_args = mock_logger.log_data_access.call_args
            assert call_args[0][0] == AuditEventType.DATA_UPDATED
            assert call_args[1]["old_value"] == old_data
            assert call_args[1]["new_value"] == new_data
    
    @pytest.mark.asyncio
    async def test_log_data_deleted(self):
        """Test log_data_deleted convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_data_access = AsyncMock()
            data = {"name": "Deleted App"}
            await log_data_deleted("app", "app123", "user456", data)
            
            call_args = mock_logger.log_data_access.call_args
            assert call_args[0][0] == AuditEventType.DATA_DELETED
            assert call_args[1]["old_value"] == data
    
    @pytest.mark.asyncio
    async def test_log_security_event(self):
        """Test log_security_event convenience function."""
        with patch('app.core.audit_logger.audit_logger') as mock_logger:
            mock_logger.log_security = AsyncMock()
            metadata = {"reason": "Too many requests"}
            await log_security_event(
                AuditEventType.RATE_LIMIT_EXCEEDED,
                AuditSeverity.WARNING,
                "192.168.1.1",
                metadata
            )
            
            call_args = mock_logger.log_security.call_args
            assert call_args[1]["metadata"] == metadata


# Global instance test
class TestGlobalAuditLogger:
    """Test global audit logger instance."""
    
    def test_audit_logger_exists(self):
        """Test that global audit_logger exists."""
        assert audit_logger is not None
        assert isinstance(audit_logger, AuditLogger)
