"""
Additional input validation hardening beyond Pydantic schemas.

Provides defense-in-depth validation for:
- SQL injection patterns
- XSS patterns in strings
- Path traversal attempts
- Command injection patterns
- NoSQL injection patterns
- LDAP injection patterns
- XML/XXE patterns
"""
import re
from typing import Any, Optional
from functools import wraps
from fastapi import HTTPException, Request
from app.core.logging import get_logger

logger = get_logger(__name__)


class ValidationError(Exception):
    """Custom validation error."""
    pass


# SQL Injection patterns
SQL_INJECTION_PATTERNS = [
    r"(\b(SELECT|INSERT|UPDATE|DELETE|DROP|CREATE|ALTER|EXEC|EXECUTE|UNION|DECLARE)\b.*\b(FROM|INTO|TABLE|DATABASE)\b)",
    r"(\b(OR|AND)\b\s+\d+\s*=\s*\d+)",
    r"(--|#|/\*|\*/)",
    r"(\b(SLEEP|BENCHMARK|WAITFOR|DELAY)\b\s*\()",
    r"(\b(LOAD_FILE|INTO OUTFILE|INTO DUMPFILE)\b)",
]

# XSS patterns
XSS_PATTERNS = [
    r"(<script[^>]*>[\s\S]*?</script>)",
    r"(javascript:)",
    r"(on\w+\s*=\s*['\"]?[^'\"\s>]+)",
    r"(<iframe[^>]*>[\s\S]*?</iframe>)",
    r"(<object[^>]*>[\s\S]*?</object>)",
    r"(<embed[^>]*>)",
]

# Path traversal patterns
PATH_TRAVERSAL_PATTERNS = [
    r"(\.\./|\.\.\\)",
    r"(%2e%2e/|%2e%2e%2f)",
    r"(\.\.//|\.\.\\\\)",
    r"(/etc/passwd|/etc/shadow|/proc/self|C:\\Windows)",
]

# Command injection patterns
COMMAND_INJECTION_PATTERNS = [
    r"[;&|`]\s*\w+",
    r"\$\([^)]+\)",
    r"`[^`]+`",
    r"\|\s*\w+",
]

# NoSQL injection patterns
NOSQL_INJECTION_PATTERNS = [
    r"(\$eq|\$ne|\$gt|\$gte|\$lt|\$lte|\$in|\$nin|\$regex|\$where|\$or|\$and)",
]

# LDAP injection patterns
LDAP_INJECTION_PATTERNS = [
    r"(\*|\(\)|\&\(|\|\()",
    r"(\))\s*(\&|\|)\s*(\()",
]

# XML/XXE patterns
XML_XXE_PATTERNS = [
    r"(<!ENTITY\s+\w+\s+SYSTEM)",
    r"(<!DOCTYPE\s+\w+\s+\[)",
    r"(file:///|http://|https://)",
]


class InputValidator:
    """Comprehensive input validation with security hardening."""
    
    MAX_STRING_LENGTH = 10000
    MAX_ARRAY_LENGTH = 1000
    MAX_DEPTH = 10
    
    @classmethod
    def validate_string(cls, value: str, field_name: str = "input") -> str:
        """
        Validate string input for security issues.
        
        Args:
            value: String to validate
            field_name: Name of the field for error messages
            
        Returns:
            Validated string
            
        Raises:
            ValidationError: If validation fails
        """
        if not isinstance(value, str):
            raise ValidationError(f"{field_name} must be a string")
        
        # Check length
        if len(value) > cls.MAX_STRING_LENGTH:
            raise ValidationError(
                f"{field_name} exceeds maximum length of {cls.MAX_STRING_LENGTH}"
            )
        
        # Check for SQL injection
        for pattern in SQL_INJECTION_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(
                    "Potential SQL injection detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for XSS
        for pattern in XSS_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(
                    "Potential XSS detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for path traversal
        for pattern in PATH_TRAVERSAL_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(
                    "Potential path traversal detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for command injection
        for pattern in COMMAND_INJECTION_PATTERNS:
            if re.search(pattern, value):
                logger.warning(
                    "Potential command injection detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for NoSQL injection
        for pattern in NOSQL_INJECTION_PATTERNS:
            if re.search(pattern, value):
                logger.warning(
                    "Potential NoSQL injection detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for LDAP injection
        for pattern in LDAP_INJECTION_PATTERNS:
            if re.search(pattern, value):
                logger.warning(
                    "Potential LDAP injection detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        # Check for XML/XXE
        for pattern in XML_XXE_PATTERNS:
            if re.search(pattern, value, re.IGNORECASE):
                logger.warning(
                    "Potential XXE detected",
                    field=field_name,
                    pattern=pattern,
                    value_preview=value[:100]
                )
                raise ValidationError(f"Invalid characters in {field_name}")
        
        return value
    
    @classmethod
    def validate_json_value(
        cls,
        value: Any,
        field_name: str = "input",
        depth: int = 0
    ) -> Any:
        """
        Recursively validate JSON values.
        
        Args:
            value: Value to validate
            field_name: Name of the field
            depth: Current recursion depth
            
        Returns:
            Validated value
        """
        if depth > cls.MAX_DEPTH:
            raise ValidationError(f"Maximum nesting depth exceeded in {field_name}")
        
        if isinstance(value, str):
            return cls.validate_string(value, field_name)
        
        elif isinstance(value, list):
            if len(value) > cls.MAX_ARRAY_LENGTH:
                raise ValidationError(
                    f"{field_name} array exceeds maximum length of {cls.MAX_ARRAY_LENGTH}"
                )
            return [
                cls.validate_json_value(item, f"{field_name}[{i}]", depth + 1)
                for i, item in enumerate(value)
            ]
        
        elif isinstance(value, dict):
            if len(value) > cls.MAX_ARRAY_LENGTH:
                raise ValidationError(
                    f"{field_name} object exceeds maximum keys of {cls.MAX_ARRAY_LENGTH}"
                )
            return {
                cls.validate_string(k, f"{field_name} key"): cls.validate_json_value(
                    v, f"{field_name}.{k}", depth + 1
                )
                for k, v in value.items()
            }
        
        elif isinstance(value, (int, float, bool)) or value is None:
            return value
        
        else:
            raise ValidationError(f"Unsupported type in {field_name}: {type(value)}")
    
    @classmethod
    def sanitize_filename(cls, filename: str) -> str:
        """
        Sanitize a filename to prevent path traversal.
        
        Args:
            filename: Original filename
            
        Returns:
            Sanitized filename
        """
        # Remove path components
        filename = filename.replace("\\", "/")
        filename = filename.split("/")[-1]
        
        # Remove null bytes
        filename = filename.replace("\x00", "")
        
        # Remove dangerous characters
        filename = re.sub(r'[<>:"|?*]', "", filename)
        
        # Ensure it's not empty
        if not filename:
            raise ValidationError("Invalid filename")
        
        return filename
    
    @classmethod
    def validate_email(cls, email: str) -> str:
        """
        Validate email format with additional security checks.
        
        Args:
            email: Email to validate
            
        Returns:
            Validated email
        """
        # Basic email pattern
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        
        if not re.match(pattern, email):
            raise ValidationError("Invalid email format")
        
        # Check length
        if len(email) > 254:
            raise ValidationError("Email too long")
        
        # Check for suspicious patterns
        if ".." in email or email.startswith(".") or email.endswith("."):
            raise ValidationError("Invalid email format")
        
        return email.lower()
    
    @classmethod
    def validate_uuid(cls, uuid_str: str) -> str:
        """
        Validate UUID format.
        
        Args:
            uuid_str: UUID string to validate
            
        Returns:
            Validated UUID
        """
        pattern = r'^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$'
        
        if not re.match(pattern, uuid_str, re.IGNORECASE):
            raise ValidationError("Invalid UUID format")
        
        return uuid_str.lower()


def validate_request_body(max_size: int = 10 * 1024 * 1024):
    """
    Decorator to validate request body size and content.
    
    Args:
        max_size: Maximum body size in bytes
    """
    def decorator(func):
        @wraps(func)
        async def wrapper(request: Request, *args, **kwargs):
            body = await request.body()
            
            if len(body) > max_size:
                raise HTTPException(
                    status_code=413,
                    detail=f"Request body too large. Maximum size: {max_size} bytes"
                )
            
            return await func(request, *args, **kwargs)
        return wrapper
    return decorator


def sanitize_html(text: str) -> str:
    """
    Basic HTML sanitization for user-generated content.
    
    Args:
        text: Text to sanitize
        
    Returns:
        Sanitized text
    """
    # Remove script tags and their content
    text = re.sub(r'<script[^>]*>[\s\S]*?</script>', '', text, flags=re.IGNORECASE)
    
    # Remove event handlers
    text = re.sub(r'\s*on\w+\s*=\s*["\'][^"\']*["\']', '', text, flags=re.IGNORECASE)
    
    # Remove javascript: URLs
    text = re.sub(r'javascript:', '', text, flags=re.IGNORECASE)
    
    # Escape remaining HTML
    text = text.replace('&', '&amp;')
    text = text.replace('<', '&lt;')
    text = text.replace('>', '&gt;')
    text = text.replace('"', '&quot;')
    text = text.replace("'", '&#x27;')
    
    return text


class RateLimitByContent:
    """
    Rate limiting based on request content hash.
    Prevents duplicate submissions.
    """
    
    def __init__(self, cache_ttl: int = 60):
        self.cache_ttl = cache_ttl
        self._cache = {}
    
    def _get_content_hash(self, content: bytes) -> str:
        """Generate hash of content."""
        import hashlib
        return hashlib.sha256(content).hexdigest()[:16]
    
    def is_duplicate(self, content: bytes, identifier: str) -> bool:
        """
        Check if content is a duplicate submission.
        
        Args:
            content: Request body content
            identifier: User/session identifier
            
        Returns:
            True if duplicate
        """
        import time
        
        content_hash = self._get_content_hash(content)
        key = f"{identifier}:{content_hash}"
        
        now = time.time()
        
        # Clean expired entries
        self._cache = {
            k: v for k, v in self._cache.items()
            if v > now
        }
        
        if key in self._cache:
            return True
        
        self._cache[key] = now + self.cache_ttl
        return False
