"""Input validation and sanitization utilities."""
import re
import bleach
from typing import Pattern
from pydantic import validator, ValidationError

# Regex patterns for common validations
SLUG_PATTERN: Pattern = re.compile(r'^[a-z0-9]+(?:-[a-z0-9]+)*$')
EMAIL_PATTERN: Pattern = re.compile(
    r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
)
URL_PATTERN: Pattern = re.compile(
    r'^https?://(?:[-\w.])+(?:[:\d]+)?(?:/(?:[\w/_.])*(?:\?(?:[\w&=%.])*)?(?:#(?:[\w.])*)?)?$'
)
USERNAME_PATTERN: Pattern = re.compile(r'^[a-zA-Z0-9_-]{3,32}$')

# Allowed HTML tags for rich text (if needed)
ALLOWED_HTML_TAGS = [
    'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
    'ul', 'ol', 'li', 'a', 'blockquote', 'code', 'pre'
]

ALLOWED_HTML_ATTRIBUTES = {
    'a': ['href', 'title'],
    '*': ['class']
}


def sanitize_html(text: str | None, strip: bool = True) -> str | None:
    """
    Sanitize HTML content to prevent XSS attacks.
    
    Args:
        text: Input text that may contain HTML
        strip: If True, strip disallowed tags; if False, escape them
        
    Returns:
        Sanitized HTML string or None if input was None
    """
    if text is None:
        return None
    
    if strip:
        return bleach.clean(
            text,
            tags=ALLOWED_HTML_TAGS,
            attributes=ALLOWED_HTML_ATTRIBUTES,
            strip=True
        )
    else:
        return bleach.clean(text, tags=[], strip=False)


def sanitize_search_query(query: str | None, max_length: int = 100) -> str | None:
    """
    Sanitize search query input.
    
    Args:
        query: Raw search query
        max_length: Maximum allowed length
        
    Returns:
        Sanitized query string or None
    """
    if not query:
        return None
    
    # Trim whitespace
    query = query.strip()
    
    # Limit length
    query = query[:max_length]
    
    # Remove control characters
    query = ''.join(char for char in query if ord(char) >= 32 or char == '\n')
    
    # Remove SQL injection patterns
    dangerous_patterns = [
        r'--',  # SQL comment
        r'/\*',  # SQL block comment start
        r'\*/',  # SQL block comment end
        r';\s*\w+',  # Statement separator followed by word
        r'\b(SELECT|INSERT|UPDATE|DELETE|DROP|UNION|EXEC|SCRIPT)\b',
    ]
    
    for pattern in dangerous_patterns:
        query = re.sub(pattern, '', query, flags=re.IGNORECASE)
    
    return query.strip() or None


def validate_slug(slug: str) -> bool:
    """
    Validate URL slug format.
    
    Args:
        slug: Slug to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not slug or len(slug) > 100:
        return False
    return bool(SLUG_PATTERN.match(slug))


def validate_email(email: str) -> bool:
    """
    Validate email format.
    
    Args:
        email: Email to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not email or len(email) > 254:
        return False
    return bool(EMAIL_PATTERN.match(email))


def validate_url(url: str, allowed_schemes: list[str] | None = None) -> bool:
    """
    Validate URL format and scheme.
    
    Args:
        url: URL to validate
        allowed_schemes: List of allowed schemes (default: http, https)
        
    Returns:
        True if valid, False otherwise
    """
    if not url or len(url) > 2048:
        return False
    
    if not URL_PATTERN.match(url):
        return False
    
    if allowed_schemes:
        scheme = url.split('://')[0].lower()
        if scheme not in allowed_schemes:
            return False
    
    return True


def validate_username(username: str) -> bool:
    """
    Validate username format.
    
    Args:
        username: Username to validate
        
    Returns:
        True if valid, False otherwise
    """
    if not username:
        return False
    return bool(USERNAME_PATTERN.match(username))


def sanitize_filename(filename: str) -> str:
    """
    Sanitize filename to prevent path traversal attacks.
    
    Args:
        filename: Original filename
        
    Returns:
        Sanitized filename
    """
    # Remove path components
    filename = filename.replace('..', '').replace('/', '').replace('\\', '')
    
    # Remove null bytes
    filename = filename.replace('\x00', '')
    
    # Limit length
    name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
    name = name[:100]
    ext = ext[:20]
    
    return f"{name}.{ext}" if ext else name


def truncate_text(text: str, max_length: int, suffix: str = "...") -> str:
    """
    Truncate text to maximum length with suffix.
    
    Args:
        text: Input text
        max_length: Maximum length
        suffix: Suffix to add if truncated
        
    Returns:
        Truncated text
    """
    if len(text) <= max_length:
        return text
    
    return text[:max_length - len(suffix)] + suffix


class ValidationMessages:
    """Standard validation error messages."""
    REQUIRED = "This field is required"
    INVALID_SLUG = "Must contain only lowercase letters, numbers, and hyphens"
    INVALID_EMAIL = "Invalid email format"
    INVALID_URL = "Invalid URL format"
    TOO_SHORT = "Must be at least {min} characters"
    TOO_LONG = "Must be at most {max} characters"
    INVALID_CHOICE = "Must be one of: {choices}"
