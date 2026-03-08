"""
Tests for validators module
"""
import pytest

from app.core.validators import (
    ValidationMessages,
    validate_slug,
    validate_search_query,
    validate_url,
    sanitize_html,
    validate_pagination_params,
)


class TestValidationMessages:
    """Test ValidationMessages constants"""
    
    def test_required_message(self):
        """Test REQUIRED constant"""
        assert ValidationMessages.REQUIRED == "This field is required"
    
    def test_invalid_slug_message(self):
        """Test INVALID_SLUG constant"""
        assert "lowercase letters, numbers, and hyphens" in ValidationMessages.INVALID_SLUG
    
    def test_slug_too_long_message(self):
        """Test SLUG_TOO_LONG constant"""
        assert "50 characters" in ValidationMessages.SLUG_TOO_LONG
    
    def test_invalid_email_message(self):
        """Test INVALID_EMAIL constant"""
        assert "valid email" in ValidationMessages.INVALID_EMAIL
    
    def test_invalid_url_message(self):
        """Test INVALID_URL constant"""
        assert "valid URL" in ValidationMessages.INVALID_URL
    
    def test_too_short_message(self):
        """Test TOO_SHORT constant"""
        assert "{min_length}" in ValidationMessages.TOO_SHORT
    
    def test_too_long_message(self):
        """Test TOO_LONG constant"""
        assert "{max_length}" in ValidationMessages.TOO_LONG
    
    def test_invalid_choice_message(self):
        """Test INVALID_CHOICE constant"""
        assert "{choices}" in ValidationMessages.INVALID_CHOICE


class TestValidateSlug:
    """Test validate_slug function"""
    
    def test_valid_slug(self):
        """Test validating a valid slug"""
        result = validate_slug("my-app")
        assert result == "my-app"
    
    def test_valid_slug_with_numbers(self):
        """Test validating slug with numbers"""
        result = validate_slug("app-123")
        assert result == "app-123"
    
    def test_valid_slug_letters_only(self):
        """Test validating slug with letters only"""
        result = validate_slug("myapp")
        assert result == "myapp"
    
    def test_none_value_returns_none(self):
        """Test that None returns None"""
        result = validate_slug(None)
        assert result is None
    
    def test_slug_too_long_raises(self):
        """Test that slug over 50 chars raises ValueError"""
        long_slug = "a" * 51
        with pytest.raises(ValueError) as exc_info:
            validate_slug(long_slug)
        assert ValidationMessages.SLUG_TOO_LONG in str(exc_info.value)
    
    def test_slug_at_max_length(self):
        """Test slug at exactly 50 chars is valid"""
        max_slug = "a" * 50
        result = validate_slug(max_slug)
        assert result == max_slug
    
    def test_slug_with_uppercase_raises(self):
        """Test that uppercase letters raise ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_slug("My-App")
        assert ValidationMessages.INVALID_SLUG in str(exc_info.value)
    
    def test_slug_with_underscore_raises(self):
        """Test that underscores raise ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_slug("my_app")
        assert ValidationMessages.INVALID_SLUG in str(exc_info.value)
    
    def test_slug_with_space_raises(self):
        """Test that spaces raise ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_slug("my app")
        assert ValidationMessages.INVALID_SLUG in str(exc_info.value)
    
    def test_slug_with_special_chars_raises(self):
        """Test that special characters raise ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_slug("my@app")
        assert ValidationMessages.INVALID_SLUG in str(exc_info.value)
    
    def test_empty_string(self):
        """Test that empty string raises ValueError"""
        # Empty string doesn't match the pattern
        with pytest.raises(ValueError):
            validate_slug("")


class TestValidateSearchQuery:
    """Test validate_search_query function"""
    
    def test_valid_search_query(self):
        """Test validating a normal search query"""
        result = validate_search_query("hello world")
        assert result == "hello world"
    
    def test_search_query_strips_whitespace(self):
        """Test that search query is stripped"""
        result = validate_search_query("  hello world  ")
        assert result == "hello world"
    
    def test_none_value_returns_none(self):
        """Test that None returns None"""
        result = validate_search_query(None)
        assert result is None
    
    def test_empty_string_returns_none(self):
        """Test that empty string returns None after stripping"""
        result = validate_search_query("   ")
        assert result is None
    
    def test_search_query_truncated(self):
        """Test that long queries are truncated to 100 chars"""
        long_query = "a" * 150
        result = validate_search_query(long_query)
        assert len(result) == 100
    
    def test_search_query_exactly_100_chars(self):
        """Test query at exactly 100 chars is not truncated"""
        query = "a" * 100
        result = validate_search_query(query)
        assert result == query
    
    def test_search_query_removes_non_ascii(self):
        """Test that non-ASCII characters are removed"""
        result = validate_search_query("héllo wörld")
        assert result == "hllo wrld"
    
    def test_search_query_keeps_common_punctuation(self):
        """Test that common punctuation is kept"""
        result = validate_search_query("hello, world! how are you?")
        assert result == "hello, world! how are you?"


class TestValidateURL:
    """Test validate_url function"""
    
    def test_valid_http_url(self):
        """Test validating HTTP URL"""
        result = validate_url("http://example.com")
        assert result == "http://example.com"
    
    def test_valid_https_url(self):
        """Test validating HTTPS URL"""
        result = validate_url("https://example.com")
        assert result == "https://example.com"
    
    def test_valid_url_with_path(self):
        """Test validating URL with path"""
        result = validate_url("https://example.com/path/to/resource")
        assert result == "https://example.com/path/to/resource"
    
    def test_valid_url_with_query(self):
        """Test validating URL with query string"""
        result = validate_url("https://example.com?foo=bar")
        assert result == "https://example.com?foo=bar"
    
    def test_valid_url_with_port(self):
        """Test validating URL with port"""
        result = validate_url("https://example.com:8080")
        assert result == "https://example.com:8080"
    
    def test_valid_localhost_url(self):
        """Test validating localhost URL"""
        result = validate_url("http://localhost:3000")
        assert result == "http://localhost:3000"
    
    def test_valid_ip_url(self):
        """Test validating IP address URL"""
        result = validate_url("http://192.168.1.1")
        assert result == "http://192.168.1.1"
    
    def test_none_value_returns_none(self):
        """Test that None returns None"""
        result = validate_url(None)
        assert result is None
    
    def test_invalid_url_no_protocol(self):
        """Test that URL without protocol raises ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_url("example.com")
        assert ValidationMessages.INVALID_URL in str(exc_info.value)
    
    def test_invalid_url_wrong_protocol(self):
        """Test that URL with wrong protocol raises ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_url("ftp://example.com")
        assert ValidationMessages.INVALID_URL in str(exc_info.value)
    
    def test_invalid_url_no_domain(self):
        """Test that URL without domain raises ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_url("https://")
        assert ValidationMessages.INVALID_URL in str(exc_info.value)
    
    def test_invalid_url_spaces(self):
        """Test that URL with spaces raises ValueError"""
        with pytest.raises(ValueError) as exc_info:
            validate_url("https://example .com")
        assert ValidationMessages.INVALID_URL in str(exc_info.value)


class TestSanitizeHTML:
    """Test sanitize_html function"""
    
    def test_removes_html_tags(self):
        """Test that HTML tags are removed"""
        result = sanitize_html("<p>Hello</p>")
        assert result == "Hello"
    
    def test_removes_nested_tags(self):
        """Test that nested HTML tags are removed"""
        result = sanitize_html("<div><p>Hello</p></div>")
        assert result == "Hello"
    
    def test_removes_multiple_tags(self):
        """Test that multiple HTML tags are removed"""
        result = sanitize_html("<b>Bold</b> and <i>Italic</i>")
        assert result == "Bold and Italic"
    
    def test_empty_string(self):
        """Test that empty string returns empty"""
        result = sanitize_html("")
        assert result == ""
    
    def test_no_html_unchanged(self):
        """Test that string without HTML is unchanged"""
        result = sanitize_html("Hello World")
        assert result == "Hello World"
    
    def test_self_closing_tag(self):
        """Test that self-closing tags are removed"""
        result = sanitize_html("Hello<br/>World")
        assert result == "HelloWorld"
    
    def test_tag_with_attributes(self):
        """Test that tags with attributes are removed"""
        result = sanitize_html('<a href="https://example.com">Link</a>')
        assert result == "Link"


class TestValidatePaginationParams:
    """Test validate_pagination_params function"""
    
    def test_default_values(self):
        """Test default pagination values"""
        page, per_page = validate_pagination_params()
        assert page == 1
        assert per_page == 12
    
    def test_custom_values(self):
        """Test custom pagination values"""
        page, per_page = validate_pagination_params(page=5, per_page=25)
        assert page == 5
        assert per_page == 25
    
    def test_page_less_than_one_normalized(self):
        """Test that page < 1 is normalized to 1"""
        page, per_page = validate_pagination_params(page=0)
        assert page == 1
        
        page, per_page = validate_pagination_params(page=-5)
        assert page == 1
    
    def test_per_page_less_than_one_normalized(self):
        """Test that per_page < 1 is normalized to 12"""
        page, per_page = validate_pagination_params(per_page=0)
        assert per_page == 12
        
        page, per_page = validate_pagination_params(per_page=-5)
        assert per_page == 12
    
    def test_per_page_above_max_normalized(self):
        """Test that per_page > max is normalized to max"""
        page, per_page = validate_pagination_params(per_page=150, max_per_page=100)
        assert per_page == 100
    
    def test_per_page_at_max(self):
        """Test that per_page at max is accepted"""
        page, per_page = validate_pagination_params(per_page=100, max_per_page=100)
        assert per_page == 100
    
    def test_custom_default_per_page(self):
        """Test custom default per_page"""
        page, per_page = validate_pagination_params(
            page=1, per_page=1, max_per_page=100
        )
        # per_page=1 is valid (>=1 and <= max_per_page=100)
        assert per_page == 1
    
    def test_zero_values_normalized(self):
        """Test that zero values are normalized"""
        page, per_page = validate_pagination_params(page=0, per_page=0)
        assert page == 1
        assert per_page == 12
