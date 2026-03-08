"""
Tests for validation_hardening module
"""
import pytest
from unittest.mock import patch, MagicMock

from app.core.validation_hardening import (
    ValidationError,
    InputValidator,
    validate_request_body,
    sanitize_html,
    RateLimitByContent,
    SQL_INJECTION_PATTERNS,
    XSS_PATTERNS,
    PATH_TRAVERSAL_PATTERNS,
    COMMAND_INJECTION_PATTERNS,
    NOSQL_INJECTION_PATTERNS,
    LDAP_INJECTION_PATTERNS,
    XML_XXE_PATTERNS,
)


class TestValidationError:
    """Test ValidationError exception"""
    
    def test_validation_error_is_exception(self):
        """Test that ValidationError is an Exception subclass"""
        assert issubclass(ValidationError, Exception)
    
    def test_validation_error_can_be_raised(self):
        """Test that ValidationError can be raised and caught"""
        with pytest.raises(ValidationError) as exc_info:
            raise ValidationError("Test error message")
        assert str(exc_info.value) == "Test error message"


class TestInputValidatorValidateString:
    """Test InputValidator.validate_string method"""
    
    def test_validate_valid_string(self):
        """Test validating a normal string"""
        result = InputValidator.validate_string("Hello World", "test_field")
        assert result == "Hello World"
    
    def test_validate_non_string_raises_error(self):
        """Test that non-string input raises ValidationError"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string(123, "test_field")
        assert "must be a string" in str(exc_info.value)
    
    def test_validate_empty_string(self):
        """Test validating empty string"""
        result = InputValidator.validate_string("", "test_field")
        assert result == ""
    
    def test_validate_string_too_long(self):
        """Test that string exceeding max length raises error"""
        long_string = "x" * (InputValidator.MAX_STRING_LENGTH + 1)
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string(long_string, "test_field")
        assert "exceeds maximum length" in str(exc_info.value)
    
    def test_validate_string_at_max_length(self):
        """Test string at exactly max length is valid"""
        max_string = "x" * InputValidator.MAX_STRING_LENGTH
        result = InputValidator.validate_string(max_string, "test_field")
        assert len(result) == InputValidator.MAX_STRING_LENGTH


class TestInputValidatorSQLInjection:
    """Test SQL injection detection"""
    
    def test_detect_select_from_pattern(self):
        """Test detection of SELECT...FROM pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("SELECT * FROM users", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_insert_into_pattern(self):
        """Test detection of INSERT...INTO pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("INSERT INTO users VALUES", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_drop_table_pattern(self):
        """Test detection of DROP TABLE pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("DROP TABLE users", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_or_1_equals_1_pattern(self):
        """Test detection of OR 1=1 pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("' OR 1=1 --", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_union_select_pattern(self):
        """Test detection of UNION SELECT pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("UNION SELECT password FROM users", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_sleep_pattern(self):
        """Test detection of SLEEP function"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("SLEEP(5)", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_comment_pattern(self):
        """Test detection of SQL comments"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("admin'--", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_load_file_pattern(self):
        """Test detection of LOAD_FILE"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("LOAD_FILE('/etc/passwd')", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_legitimate_string_with_sql_keywords(self):
        """Test that legitimate strings with SQL-like words pass"""
        # These should not trigger detection
        result = InputValidator.validate_string("Selection of products", "description")
        assert result == "Selection of products"
        
        result = InputValidator.validate_string("Update your profile", "description")
        assert result == "Update your profile"


class TestInputValidatorXSSDetection:
    """Test XSS pattern detection"""
    
    def test_detect_script_tag(self):
        """Test detection of script tags"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<script>alert('xss')</script>", "content")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_javascript_protocol(self):
        """Test detection of javascript: protocol"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("javascript:alert('xss')", "url")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_event_handler(self):
        """Test detection of event handlers"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<img onerror=alert('xss')>", "content")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_iframe_tag(self):
        """Test detection of iframe tags"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<iframe src='evil.com'></iframe>", "content")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_object_tag(self):
        """Test detection of object tags"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<object data='evil.swf'></object>", "content")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_embed_tag(self):
        """Test detection of embed tags"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<embed src='evil.swf'>", "content")
        assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorPathTraversal:
    """Test path traversal detection"""
    
    def test_detect_dotdot_slash(self):
        """Test detection of ../ pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("../../../etc/passwd", "path")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_dotdot_backslash(self):
        """Test detection of ..\\ pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("..\\..\\windows\\system32", "path")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_encoded_dotdot(self):
        """Test detection of encoded .. pattern"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("%2e%2e/etc/passwd", "path")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_etc_passwd(self):
        """Test detection of /etc/passwd reference"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("/etc/passwd", "path")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_windows_path(self):
        """Test detection of Windows system path"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("C:\\Windows\\System32", "path")
        assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorCommandInjection:
    """Test command injection detection"""
    
    def test_detect_semicolon_command(self):
        """Test detection of semicolon command chaining"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("; rm -rf /", "command")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_backtick_command(self):
        """Test detection of backtick command substitution"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("`whoami`", "command")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_dollar_paren_command(self):
        """Test detection of $() command substitution"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("$(whoami)", "command")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_pipe_command(self):
        """Test detection of pipe command chaining"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("| cat /etc/passwd", "command")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_ampersand_command(self):
        """Test detection of ampersand command chaining"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("& echo hacked", "command")
        assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorNoSQLInjection:
    """Test NoSQL injection detection"""
    
    def test_detect_nosql_operators(self):
        """Test detection of NoSQL operators"""
        nosql_patterns = [
            "{$ne: null}",
            "{$gt: ''}",
            "{$regex: '.*'}",
            "{$where: 'this.password.length > 0'}",
            "{$or: [{}, {}]}",
        ]
        for pattern in nosql_patterns:
            with pytest.raises(ValidationError) as exc_info:
                InputValidator.validate_string(pattern, "query")
            assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorLDAPInjection:
    """Test LDAP injection detection"""
    
    def test_detect_ldap_wildcard(self):
        """Test detection of LDAP wildcard"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("*)(uid=*))(&(uid=*", "query")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_ldap_and_or(self):
        """Test detection of LDAP AND/OR injection"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("*)(&(objectClass=*)", "query")
        assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorXXE:
    """Test XXE detection"""
    
    def test_detect_entity_system(self):
        """Test detection of external entity"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<!ENTITY xxe SYSTEM 'file:///etc/passwd'>", "xml")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_doctype(self):
        """Test detection of DOCTYPE declaration"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("<!DOCTYPE foo [", "xml")
        assert "Invalid characters" in str(exc_info.value)
    
    def test_detect_file_protocol(self):
        """Test detection of file:// protocol"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_string("file:///etc/passwd", "url")
        assert "Invalid characters" in str(exc_info.value)


class TestInputValidatorValidateJSONValue:
    """Test InputValidator.validate_json_value method"""
    
    def test_validate_string_value(self):
        """Test validating a string JSON value"""
        result = InputValidator.validate_json_value("test", "field")
        assert result == "test"
    
    def test_validate_integer_value(self):
        """Test validating an integer JSON value"""
        result = InputValidator.validate_json_value(42, "field")
        assert result == 42
    
    def test_validate_float_value(self):
        """Test validating a float JSON value"""
        result = InputValidator.validate_json_value(3.14, "field")
        assert result == 3.14
    
    def test_validate_boolean_value(self):
        """Test validating a boolean JSON value"""
        assert InputValidator.validate_json_value(True, "field") is True
        assert InputValidator.validate_json_value(False, "field") is False
    
    def test_validate_null_value(self):
        """Test validating a null JSON value"""
        result = InputValidator.validate_json_value(None, "field")
        assert result is None
    
    def test_validate_list_value(self):
        """Test validating a list JSON value"""
        result = InputValidator.validate_json_value(["a", "b", "c"], "field")
        assert result == ["a", "b", "c"]
    
    def test_validate_dict_value(self):
        """Test validating a dict JSON value"""
        result = InputValidator.validate_json_value({"key": "value"}, "field")
        assert result == {"key": "value"}
    
    def test_validate_nested_structure(self):
        """Test validating a nested JSON structure"""
        data = {
            "name": "Test",
            "items": ["a", "b"],
            "nested": {"key": "value"}
        }
        result = InputValidator.validate_json_value(data, "field")
        assert result == data
    
    def test_validate_list_with_sql_injection(self):
        """Test that SQL injection in list items is detected"""
        with pytest.raises(ValidationError):
            InputValidator.validate_json_value(["normal", "SELECT * FROM users"], "field")
    
    def test_validate_dict_with_xss(self):
        """Test that XSS in dict values is detected"""
        with pytest.raises(ValidationError):
            InputValidator.validate_json_value({"content": "<script>alert(1)</script>"}, "field")
    
    def test_validate_list_too_long(self):
        """Test that lists exceeding max length raise error"""
        long_list = ["item"] * (InputValidator.MAX_ARRAY_LENGTH + 1)
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_json_value(long_list, "field")
        assert "exceeds maximum" in str(exc_info.value)
    
    def test_validate_dict_too_many_keys(self):
        """Test that dicts with too many keys raise error"""
        big_dict = {f"key_{i}": "value" for i in range(InputValidator.MAX_ARRAY_LENGTH + 1)}
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_json_value(big_dict, "field")
        assert "exceeds maximum" in str(exc_info.value)
    
    def test_validate_max_depth_exceeded(self):
        """Test that exceeding max nesting depth raises error"""
        deep_dict = {"level1": {"level2": {"level3": {"level4": {"level5": {"level6": {"level7": {"level8": {"level9": {"level10": {"level11": "deep"}}}}}}}}}}}
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_json_value(deep_dict, "field")
        assert "nesting depth exceeded" in str(exc_info.value)
    
    def test_validate_unsupported_type(self):
        """Test that unsupported types raise error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_json_value(set([1, 2, 3]), "field")
        assert "Unsupported type" in str(exc_info.value)


class TestInputValidatorSanitizeFilename:
    """Test InputValidator.sanitize_filename method"""
    
    def test_sanitize_simple_filename(self):
        """Test sanitizing a simple filename"""
        result = InputValidator.sanitize_filename("document.pdf")
        assert result == "document.pdf"
    
    def test_sanitize_path_traversal(self):
        """Test sanitizing filename with path traversal"""
        result = InputValidator.sanitize_filename("../../../etc/passwd")
        assert result == "passwd"
        assert ".." not in result
    
    def test_sanitize_backslash_path(self):
        """Test sanitizing filename with backslash path"""
        result = InputValidator.sanitize_filename("..\\windows\\system32\\file.exe")
        assert result == "file.exe"
    
    def test_sanitize_null_bytes(self):
        """Test sanitizing filename with null bytes"""
        result = InputValidator.sanitize_filename("file\x00.exe")
        assert result == "file.exe"
    
    def test_sanitize_dangerous_chars(self):
        """Test sanitizing filename with dangerous characters"""
        result = InputValidator.sanitize_filename("file<>:\"|?*.txt")
        assert result == "file.txt"
    
    def test_sanitize_empty_filename_raises(self):
        """Test that empty filename after sanitization raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.sanitize_filename("<>:\"|?*")
        assert "Invalid filename" in str(exc_info.value)


class TestInputValidatorValidateEmail:
    """Test InputValidator.validate_email method"""
    
    def test_validate_valid_email(self):
        """Test validating a valid email"""
        result = InputValidator.validate_email("user@example.com")
        assert result == "user@example.com"
    
    def test_validate_email_lowercase(self):
        """Test that email is converted to lowercase"""
        result = InputValidator.validate_email("USER@EXAMPLE.COM")
        assert result == "user@example.com"
    
    def test_validate_email_with_plus(self):
        """Test validating email with plus sign"""
        result = InputValidator.validate_email("user+tag@example.com")
        assert result == "user+tag@example.com"
    
    def test_validate_invalid_email_no_at(self):
        """Test that email without @ raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email("userexample.com")
        assert "Invalid email format" in str(exc_info.value)
    
    def test_validate_invalid_email_no_domain(self):
        """Test that email without domain raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email("user@")
        assert "Invalid email format" in str(exc_info.value)
    
    def test_validate_invalid_email_double_dot(self):
        """Test that email with double dot raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email("user..name@example.com")
        assert "Invalid email format" in str(exc_info.value)
    
    def test_validate_invalid_email_starting_dot(self):
        """Test that email starting with dot raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email(".user@example.com")
        assert "Invalid email format" in str(exc_info.value)
    
    def test_validate_email_too_long(self):
        """Test that very long email raises error"""
        long_email = "a" * 250 + "@example.com"
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_email(long_email)
        assert "Email too long" in str(exc_info.value)


class TestInputValidatorValidateUUID:
    """Test InputValidator.validate_uuid method"""
    
    def test_validate_valid_uuid(self):
        """Test validating a valid UUID"""
        result = InputValidator.validate_uuid("123e4567-e89b-12d3-a456-426614174000")
        assert result == "123e4567-e89b-12d3-a456-426614174000"
    
    def test_validate_uuid_uppercase(self):
        """Test that UUID is converted to lowercase"""
        result = InputValidator.validate_uuid("123E4567-E89B-12D3-A456-426614174000")
        assert result == "123e4567-e89b-12d3-a456-426614174000"
    
    def test_validate_invalid_uuid_format(self):
        """Test that invalid UUID format raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_uuid("not-a-uuid")
        assert "Invalid UUID format" in str(exc_info.value)
    
    def test_validate_invalid_uuid_too_short(self):
        """Test that too short UUID raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_uuid("123e4567-e89b-12d3-a456")
        assert "Invalid UUID format" in str(exc_info.value)
    
    def test_validate_invalid_uuid_no_hyphens(self):
        """Test that UUID without hyphens raises error"""
        with pytest.raises(ValidationError) as exc_info:
            InputValidator.validate_uuid("123e4567e89b12d3a456426614174000")
        assert "Invalid UUID format" in str(exc_info.value)


class TestValidateRequestBody:
    """Test validate_request_body decorator"""
    
    @pytest.mark.asyncio
    async def test_validate_body_under_limit(self):
        """Test that body under limit passes"""
        mock_request = MagicMock()
        async def mock_body(): return b"x" * 100
        mock_request.body = mock_body
        
        @validate_request_body(max_size=1000)
        async def handler(request):
            return "success"
        
        result = await handler(mock_request)
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_validate_body_over_limit(self):
        """Test that body over limit raises HTTPException"""
        from fastapi import HTTPException
        mock_request = MagicMock()
        async def mock_body():
            return b"x" * 2000
        mock_request.body = mock_body
        
        @validate_request_body(max_size=1000)
        async def handler(request):
            return "success"
        
        with pytest.raises(HTTPException) as exc_info:
            await handler(mock_request)
        assert exc_info.value.status_code == 413
        assert "too large" in str(exc_info.value.detail)


class TestSanitizeHTML:
    """Test sanitize_html function"""
    
    def test_sanitize_removes_script_tags(self):
        """Test that script tags are removed"""
        result = sanitize_html("<script>alert('xss')</script>Hello")
        assert "<script>" not in result
        assert "alert" not in result
    
    def test_sanitize_removes_event_handlers(self):
        """Test that event handlers are removed"""
        result = sanitize_html('<img onerror="alert(1)" src="x">')
        assert "onerror" not in result
    
    def test_sanitize_removes_javascript_protocol(self):
        """Test that javascript: protocol is removed"""
        result = sanitize_html('<a href="javascript:alert(1)">Click</a>')
        assert "javascript:" not in result
    
    def test_sanitize_escapes_html_entities(self):
        """Test that HTML entities are escaped"""
        result = sanitize_html("<div>Hello</div>")
        assert "&lt;div&gt;" in result
        assert "<div>" not in result
    
    def test_sanitize_escapes_quotes(self):
        """Test that quotes are escaped"""
        result = sanitize_html('"quoted"')
        assert "&quot;" in result
    
    def test_sanitize_plain_text_unchanged(self):
        """Test that plain text is preserved"""
        result = sanitize_html("Hello World")
        assert "Hello World" in result


class TestRateLimitByContent:
    """Test RateLimitByContent class"""
    
    def test_init_default_ttl(self):
        """Test initialization with default TTL"""
        rl = RateLimitByContent()
        assert rl.cache_ttl == 60
        assert rl._cache == {}
    
    def test_init_custom_ttl(self):
        """Test initialization with custom TTL"""
        rl = RateLimitByContent(cache_ttl=120)
        assert rl.cache_ttl == 120
    
    def test_is_duplicate_first_submission(self):
        """Test that first submission is not duplicate"""
        rl = RateLimitByContent()
        content = b"test content"
        result = rl.is_duplicate(content, "user123")
        assert result is False
    
    def test_is_duplicate_second_submission(self):
        """Test that second identical submission is duplicate"""
        rl = RateLimitByContent()
        content = b"test content"
        rl.is_duplicate(content, "user123")
        result = rl.is_duplicate(content, "user123")
        assert result is True
    
    def test_is_duplicate_different_user(self):
        """Test that same content from different user is not duplicate"""
        rl = RateLimitByContent()
        content = b"test content"
        rl.is_duplicate(content, "user123")
        result = rl.is_duplicate(content, "user456")
        assert result is False
    
    def test_is_duplicate_different_content(self):
        """Test that different content from same user is not duplicate"""
        rl = RateLimitByContent()
        rl.is_duplicate(b"content1", "user123")
        result = rl.is_duplicate(b"content2", "user123")
        assert result is False
    
    def test_cache_expires(self):
        """Test that cache entries expire after TTL"""
        rl = RateLimitByContent(cache_ttl=0)  # Immediate expiration
        content = b"test content"
        rl.is_duplicate(content, "user123")
        # Entry should be expired and cleaned on next check
        result = rl.is_duplicate(content, "user123")
        assert result is False  # Not duplicate because cache expired
    
    def test_get_content_hash_consistency(self):
        """Test that content hash is consistent"""
        rl = RateLimitByContent()
        content = b"test content"
        hash1 = rl._get_content_hash(content)
        hash2 = rl._get_content_hash(content)
        assert hash1 == hash2
        assert len(hash1) == 16  # First 16 chars of SHA256
    
    def test_get_content_hash_different_content(self):
        """Test that different content produces different hashes"""
        rl = RateLimitByContent()
        hash1 = rl._get_content_hash(b"content1")
        hash2 = rl._get_content_hash(b"content2")
        assert hash1 != hash2
