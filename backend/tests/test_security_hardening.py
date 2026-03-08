"""
Tests for Security Hardening Features
"""
import pytest
from datetime import datetime, timedelta

from app.core.security_hardening import (
    PasswordPolicy,
    HSTSSettings,
    SessionTimeoutManager,
    SECURITY_TXT_TEMPLATE,
)


class TestPasswordPolicy:
    """Test PasswordPolicy"""
    
    @pytest.fixture
    def policy(self):
        return PasswordPolicy()
    
    def test_valid_password(self, policy):
        """Test valid password passes"""
        result = policy.validate("SecurePass123!")
        assert result["valid"] is True
        assert len(result["errors"]) == 0
    
    def test_password_too_short(self, policy):
        """Test short password fails"""
        result = policy.validate("Short1!")
        assert result["valid"] is False
        assert any("at least" in e for e in result["errors"])
    
    def test_password_no_uppercase(self, policy):
        """Test password without uppercase fails"""
        result = policy.validate("lowercase123!")
        assert result["valid"] is False
        assert any("uppercase" in e for e in result["errors"])
    
    def test_password_no_lowercase(self, policy):
        """Test password without lowercase fails"""
        result = policy.validate("UPPERCASE123!")
        assert result["valid"] is False
        assert any("lowercase" in e for e in result["errors"])
    
    def test_password_no_digit(self, policy):
        """Test password without digit fails"""
        result = policy.validate("NoDigitsHere!")
        assert result["valid"] is False
        assert any("digit" in e for e in result["errors"])
    
    def test_password_no_special(self, policy):
        """Test password without special char fails"""
        result = policy.validate("NoSpecial123")
        assert result["valid"] is False
        assert any("special" in e for e in result["errors"])
    
    def test_common_password(self, policy):
        result = policy.validate("password")  # Common password
        assert result["valid"] is False
        assert any("common" in e.lower() for e in result["errors"])
    
    def test_password_contains_username(self, policy):
        """Test password containing username fails"""
        result = policy.validate("myusername123!", username="myusername")
        assert result["valid"] is False
        assert any("username" in e for e in result["errors"])
    
    def test_password_contains_email(self, policy):
        """Test password containing email fails"""
        result = policy.validate("john123!", email="john@example.com")
        assert result["valid"] is False
        assert any("email" in e for e in result["errors"])
    
    def test_password_strength_very_strong(self, policy):
        """Test very strong password strength"""
        result = policy.validate("VeryStrongP@ssw0rd123!")
        assert result["strength"] == "very_strong"
    
    def test_password_strength_strong(self, policy):
        """Test strong password strength"""
        result = policy.validate("StrongP@ss1")
        assert result["strength"] == "strong"
    
    def test_password_strength_weak(self, policy):
        """Test weak password strength"""
        result = policy.validate("abc123")
        assert result["strength"] in ["weak", "medium"]


class TestHSTSSettings:
    """Test HSTSSettings"""
    
    def test_default_settings(self):
        """Test default HSTS settings"""
        settings = HSTSSettings()
        header = settings.get_header_value()
        
        assert "max-age=31536000" in header
        assert "includeSubDomains" in header
        assert "preload" in header
    
    def test_custom_settings(self):
        """Test custom HSTS settings"""
        settings = HSTSSettings(
            max_age=86400,
            include_subdomains=False,
            preload=False,
        )
        header = settings.get_header_value()
        
        assert "max-age=86400" in header
        assert "includeSubDomains" not in header
        assert "preload" not in header


class TestSessionTimeoutManager:
    """Test SessionTimeoutManager"""
    
    @pytest.fixture
    def manager(self):
        return SessionTimeoutManager()
    
    def test_active_session(self, manager):
        """Test active session status"""
        session_start = datetime.utcnow()
        status = manager.get_session_status(session_start)
        
        assert status["active"] is True
        assert status["remaining"] > 0
    
    def test_expired_session(self, manager):
        """Test expired session status"""
        session_start = datetime.utcnow() - timedelta(hours=1)
        status = manager.get_session_status(session_start)
        
        assert status["active"] is False
        assert status["remaining"] == 0
    
    def test_warning_threshold(self, manager):
        """Test warning when near timeout"""
        session_start = datetime.utcnow() - timedelta(minutes=26)
        status = manager.get_session_status(session_start)
        
        assert status["warning"] is True
    
    def test_no_warning(self, manager):
        """Test no warning when time remaining"""
        session_start = datetime.utcnow() - timedelta(minutes=10)
        status = manager.get_session_status(session_start)
        
        assert status["warning"] is False


class TestSecurityTxt:
    """Test security.txt template"""
    
    def test_template_contains_required_fields(self):
        """Test security.txt contains required fields"""
        assert "Contact:" in SECURITY_TXT_TEMPLATE
        assert "Expires:" in SECURITY_TXT_TEMPLATE
        assert "Preferred-Languages:" in SECURITY_TXT_TEMPLATE
        assert "Canonical:" in SECURITY_TXT_TEMPLATE
    
    def test_template_formatting(self):
        """Test security.txt template formatting"""
        expires = (datetime.utcnow() + timedelta(days=365)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        formatted = SECURITY_TXT_TEMPLATE.format(expires=expires)
        
        assert expires in formatted
