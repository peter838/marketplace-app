"""
Input Sanitization Module

Provides comprehensive input sanitization to prevent:
- XSS (Cross-Site Scripting)
- SQL Injection
- Command Injection
- Path Traversal
- NoSQL Injection
"""
import html
import re
from typing import Any, Dict, List, Optional, Union
from urllib.parse import unquote

import bleach
from bleach.css_sanitizer import CSSSanitizer


class InputSanitizer:
    """Comprehensive input sanitization for various attack vectors."""
    
    # SQL injection patterns
    SQL_PATTERNS = [
        r"(\\%27)|(\\')|(\\-\\-)|(\\%23)|(#)",
        r"((\\%3D)|(=))[^\\n]*((\\%27)|(\\')|(\\-\\-)|(\\%3B)|(;))",
        r"\\w*((\\%27)|(\\'))((\\%6F)|o|(\\%4F))((\\%72)|r|(\\%52))",
        r"((\\%27)|(\\'))union",
        r"exec(\\s|\\+)+(s|x)p\\w+",
        r"UNION\\s+SELECT",
        r"INSERT\\s+INTO",
        r"DELETE\\s+FROM",
        r"DROP\\s+TABLE",
    ]
    
    # Path traversal patterns
    PATH_TRAVERSAL_PATTERNS = [
        r"\\.\\./",
        r"\\.\\.\\\\",
        r"%2e%2e%2f",
        r"%2e%2e/",
        r"\\.\\.\\/",
    ]
    
    # Allowed HTML tags and attributes for rich text
    ALLOWED_TAGS = [
        'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4', 'h5', 'h6',
        'ul', 'ol', 'li', 'a', 'blockquote', 'code', 'pre'
    ]
    
    ALLOWED_ATTRIBUTES = {
        'a': ['href', 'title'],
        '*': ['class']
    }
    
    ALLOWED_PROTOCOLS = ['http', 'https', 'mailto']
    
    def __init__(self):
        self.sql_regex = [re.compile(pattern, re.IGNORECASE) for pattern in self.SQL_PATTERNS]
        self.path_regex = [re.compile(pattern, re.IGNORECASE) for pattern in self.PATH_TRAVERSAL_PATTERNS]
        
        # Initialize bleach cleaner
        self.css_sanitizer = CSSSanitizer(allowed_css_properties=['color', 'background-color'])
        self.html_cleaner = bleach.Cleaner(
            tags=self.ALLOWED_TAGS,
            attributes=self.ALLOWED_ATTRIBUTES,
            protocols=self.ALLOWED_PROTOCOLS,
            css_sanitizer=self.css_sanitizer
        )
    
    def sanitize_html(self, text: str, allow_markup: bool = True) -> str:
        """Sanitize HTML content."""
        if not isinstance(text, str):
            text = str(text)
        
        if not allow_markup:
            return bleach.clean(text, tags=[], strip=True)
        
        return self.html_cleaner.clean(text)
    
    def escape_html(self, text: str) -> str:
        """Escape HTML entities to prevent XSS."""
        if not isinstance(text, str):
            text = str(text)
        return html.escape(text)
    
    def check_sql_injection(self, value: str) -> bool:
        """Check if value contains SQL injection patterns."""
        if not isinstance(value, str):
            return False
        
        decoded = unquote(value)
        for pattern in self.sql_regex:
            if pattern.search(value) or pattern.search(decoded):
                return True
        return False
    
    def check_path_traversal(self, value: str) -> bool:
        """Check if value contains path traversal patterns."""
        if not isinstance(value, str):
            return False
        
        decoded = unquote(value)
        for pattern in self.path_regex:
            if pattern.search(value) or pattern.search(decoded):
                return True
        return False
    
    def sanitize_string(self, value: str, max_length: int = 1000, allow_markup: bool = False) -> str:
        """Sanitize a string value."""
        if not isinstance(value, str):
            value = str(value)
        
        if self.check_sql_injection(value):
            raise ValueError("Potential SQL injection detected")
        
        if allow_markup:
            value = self.sanitize_html(value, allow_markup=True)
        else:
            value = self.escape_html(value)
        
        if len(value) > max_length:
            value = value[:max_length]
        
        return value
    
    def sanitize_search_query(self, query: str, max_length: int = 200) -> str:
        """Sanitize search query input."""
        if not isinstance(query, str):
            query = str(query)
        
        if self.check_sql_injection(query):
            raise ValueError("Invalid characters in search query")
        
        sanitized = re.sub(r'[^\\u0000-\\u007F]', '', query)
        sanitized = re.sub(r'[<>\";\`|\&\$\(\)\{\}\[\]\\\\]', '', sanitized)
        
        if len(sanitized) > max_length:
            sanitized = sanitized[:max_length]
        
        return sanitized.strip()
    
    def sanitize_filename(self, filename: str) -> str:
        """Sanitize filename to prevent path traversal."""
        if not isinstance(filename, str):
            filename = str(filename)
        
        if self.check_path_traversal(filename):
            raise ValueError("Path traversal attempt detected in filename")
        
        filename = filename.replace('\\\\', '/')
        filename = filename.split('/')[-1]
        filename = filename.replace('\\x00', '')
        
        if len(filename) > 255:
            name, ext = filename.rsplit('.', 1) if '.' in filename else (filename, '')
            filename = name[:250] + ('.' + ext if ext else '')
        
        return filename
    
    def sanitize_email(self, email: str) -> Optional[str]:
        """Validate and sanitize email address."""
        if not isinstance(email, str):
            return None
        
        email = email.strip().lower()
        
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\\.[a-zA-Z]{2,}$'
        if not re.match(pattern, email):
            return None
        
        if len(email) > 254:
            return None
        
        return email
    
    def sanitize_dict(self, data: Dict[str, Any], allowed_fields: Optional[List[str]] = None, max_depth: int = 5) -> Dict[str, Any]:
        """Recursively sanitize dictionary values."""
        if max_depth <= 0:
            return {}
        
        result = {}
        for key, value in data.items():
            if allowed_fields is not None and key not in allowed_fields:
                continue
            
            safe_key = self.sanitize_string(key, max_length=100, allow_markup=False)
            
            if isinstance(value, str):
                result[safe_key] = self.sanitize_string(value)
            elif isinstance(value, dict):
                result[safe_key] = self.sanitize_dict(value, None, max_depth - 1)
            elif isinstance(value, list):
                result[safe_key] = self.sanitize_list(value, max_depth - 1)
            elif isinstance(value, (int, float, bool)):
                result[safe_key] = value
            elif value is None:
                result[safe_key] = None
            else:
                result[safe_key] = self.sanitize_string(str(value))
        
        return result
    
    def sanitize_list(self, data: List[Any], max_depth: int = 5) -> List[Any]:
        """Recursively sanitize list values."""
        if max_depth <= 0:
            return []
        
        result = []
        for item in data:
            if isinstance(item, str):
                result.append(self.sanitize_string(item))
            elif isinstance(item, dict):
                result.append(self.sanitize_dict(item, None, max_depth - 1))
            elif isinstance(item, list):
                result.append(self.sanitize_list(item, max_depth - 1))
            elif isinstance(item, (int, float, bool)):
                result.append(item)
            elif item is None:
                result.append(None)
            else:
                result.append(self.sanitize_string(str(item)))
        
        return result


sanitizer = InputSanitizer()


def sanitize_input(value: Union[str, Dict, List], input_type: str = "string", **kwargs) -> Union[str, Dict, List]:
    """Convenience function for sanitizing input."""
    if input_type == "string":
        return sanitizer.sanitize_string(value, **kwargs)
    elif input_type == "html":
        return sanitizer.sanitize_html(value, **kwargs)
    elif input_type == "email":
        return sanitizer.sanitize_email(value)
    elif input_type == "filename":
        return sanitizer.sanitize_filename(value)
    elif input_type == "search":
        return sanitizer.sanitize_search_query(value, **kwargs)
    elif input_type == "dict":
        return sanitizer.sanitize_dict(value, **kwargs)
    elif input_type == "list":
        return sanitizer.sanitize_list(value, **kwargs)
    else:
        return sanitizer.sanitize_string(value)
