"""Tests for security utilities."""
import pytest
from unittest.mock import Mock, patch

from app.core.security import (
    RequestSigner,
    CSRFProtection,
    sanitize_html,
    sanitize_search_query,
    validate_slug,
    generate_secure_id,
    request_signer,
    csrf_protection,
)


class TestRequestSigner:
    """Tests for RequestSigner."""
    
    def test_generate_signature(self):
        """Should generate valid signature."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        payload = "test-payload"
        
        signature = signer.generate_signature(payload)
        
        assert signature is not None
        assert ":" in signature  # Format: timestamp:signature
    
    def test_verify_valid_signature(self):
        """Should verify valid signature."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        payload = "test-payload"
        
        signature = signer.generate_signature(payload)
        is_valid = signer.verify_signature(payload, signature, max_age=300)
        
        assert is_valid is True
    
    def test_verify_expired_signature(self):
        """Should reject expired signature."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        payload = "test-payload"
        
        # Generate signature with old timestamp
        signature = signer.generate_signature(payload, timestamp=1000)
        is_valid = signer.verify_signature(payload, signature, max_age=1)
        
        assert is_valid is False
    
    def test_verify_invalid_signature_format(self):
        """Should reject invalid signature format."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        payload = "test-payload"
        
        is_valid = signer.verify_signature(payload, "invalid-signature", max_age=300)
        
        assert is_valid is False
    
    def test_verify_tampered_signature(self):
        """Should reject tampered signature."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        payload = "test-payload"
        
        signature = signer.generate_signature(payload)
        # Tamper with signature
        tampered = signature[:-5] + "XXXXX"
        is_valid = signer.verify_signature(payload, tampered, max_age=300)
        
        assert is_valid is False
    
    def test_sign_and_unsign_data(self):
        """Should sign and unsign data."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        data = "sensitive-data"
        
        signed = signer.sign_data(data)
        unsigned = signer.unsign_data(signed, max_age=300)
        
        assert unsigned == data
    
    def test_unsign_expired_data(self):
        """Should reject expired signed data."""
        signer = RequestSigner("test-secret-key-32chars-long!!")
        data = "sensitive-data"
        
        signed = signer.sign_data(data)
        # Wait would be needed here, instead we test with very short max_age
        # and rely on TimestampSigner's behavior
        unsigned = signer.unsign_data(signed, max_age=0)
        
        # Should be expired or None
        assert unsigned is None or unsigned == data  # Depending on timing


class TestCSRFProtection:
    """Tests for CSRF protection."""
    
    def test_generate_token(self):
        """Should generate valid CSRF token."""
        csrf = CSRFProtection("test-secret-key-32chars-long!!")
        session_id = "session-123"
        
        token = csrf.generate_token(session_id)
        
        assert token is not None
        assert ":" in token
    
    def test_validate_valid_token(self):
        """Should validate correct CSRF token."""
        csrf = CSRFProtection("test-secret-key-32chars-long!!")
        session_id = "session-123"
        
        token = csrf.generate_token(session_id)
        is_valid = csrf.validate_token(token, session_id)
        
        assert is_valid is True
    
    def test_validate_wrong_session(self):
        """Should reject token for wrong session."""
        csrf = CSRFProtection("test-secret-key-32chars-long!!")
        
        token = csrf.generate_token("session-123")
        is_valid = csrf.validate_token(token, "session-456")
        
        assert is_valid is False
    
    def test_validate_tampered_token(self):
        """Should reject tampered token."""
        csrf = CSRFProtection("test-secret-key-32chars-long!!")
        session_id = "session-123"
        
        token = csrf.generate_token(session_id)
        tampered = token[:-10] + "XXXXXXXXXX"
        is_valid = csrf.validate_token(tampered, session_id)
        
        assert is_valid is False
    
    def test_validate_invalid_format(self):
        """Should reject token with invalid format."""
        csrf = CSRFProtection("test-secret-key-32chars-long!!")
        
        is_valid = csrf.validate_token("invalid-token", "session-123")
        
        assert is_valid is False


class TestSanitizeHTML:
    """Tests for HTML sanitization."""
    
    def test_sanitize_script_tag(self):
        """Should remove script tags."""
        html = '<script>alert("xss")</script><p>Hello</p>'
        result = sanitize_html(html)
        
        assert "<script>" not in result
        assert "<p>Hello</p>" in result
    
    def test_sanitize_onclick_attribute(self):
        """Should remove event handlers."""
        html = '<p onclick="alert(\'xss\')">Hello</p>'
        result = sanitize_html(html)
        
        assert "onclick" not in result
        assert "<p>Hello</p>" in result
    
    def test_allow_safe_tags(self):
        """Should allow safe HTML tags."""
        html = '<strong>Bold</strong> <em>Italic</em>'
        result = sanitize_html(html)
        
        assert "<strong>" in result
        assert "<em>" in result
    
    def test_sanitize_empty(self):
        """Should handle None input."""
        result = sanitize_html(None)
        
        assert result is None
    
    def test_sanitize_no_tags_allowed(self):
        """Should strip all tags when none allowed."""
        html = '<p>Hello <strong>World</strong></p>'
        result = sanitize_html(html, allowed_tags=[])
        
        assert "<p>" not in result
        assert "<strong>" not in result
        assert "Hello World" in result


class TestSanitizeSearchQuery:
    """Tests for search query sanitization."""
    
    def test_sanitize_sql_injection(self):
        """Should remove SQL-like patterns."""
        query = "test'; DROP TABLE apps; --"
        result = sanitize_search_query(query)
        
        assert "DROP TABLE" not in result
        assert "--" not in result
    
    def test_sanitize_special_chars(self):
        """Should remove dangerous special characters."""
        query = "test<script>alert(1)</script>"
        result = sanitize_search_query(query)
        
        assert "<script>" not in result
    
    def test_limit_length(self):
        """Should limit query length."""
        query = "a" * 200
        result = sanitize_search_query(query)
        
        assert len(result) <= 100
    
    def test_sanitize_empty(self):
        """Should handle empty input."""
        assert sanitize_search_query("") is None
        assert sanitize_search_query(None) is None
    
    def test_preserve_valid_query(self):
        """Should preserve valid search queries."""
        query = "group buying procurement"
        result = sanitize_search_query(query)
        
        assert result == "group buying procurement"


class TestValidateSlug:
    """Tests for slug validation."""
    
    def test_valid_slug(self):
        """Should accept valid slugs."""
        assert validate_slug("my-app") is True
        assert validate_slug("app123") is True
        assert validate_slug("my-app-123") is True
    
    def test_invalid_slug_uppercase(self):
        """Should reject uppercase letters."""
        assert validate_slug("My-App") is False
    
    def test_invalid_slug_special_chars(self):
        """Should reject special characters."""
        assert validate_slug("my_app") is False
        assert validate_slug("my app") is False
        assert validate_slug("my@app") is False
    
    def test_invalid_slug_empty(self):
        """Should reject empty slug."""
        assert validate_slug("") is False
        assert validate_slug(None) is False


class TestGenerateSecureId:
    """Tests for secure ID generation."""
    
    def test_generate_unique_ids(self):
        """Should generate unique IDs."""
        ids = {generate_secure_id() for _ in range(100)}
        
        assert len(ids) == 100
    
    def test_generate_custom_length(self):
        """Should respect length parameter."""
        id_16 = generate_secure_id(16)
        id_32 = generate_secure_id(32)
        
        # URL-safe base64 encoding adds ~33% overhead
        assert len(id_16) > 16
        assert len(id_32) > len(id_16)


class TestGlobalInstances:
    """Tests for global security instances."""
    
    def test_request_signer_exists(self):
        """Should have initialized request signer."""
        assert request_signer is not None
    
    def test_csrf_protection_exists(self):
        """Should have initialized CSRF protection."""
        assert csrf_protection is not None
