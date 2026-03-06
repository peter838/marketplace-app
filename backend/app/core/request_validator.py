"""
Request Validation Middleware

Provides comprehensive request validation:
- JSON schema validation
- Content-Type enforcement
- Payload size limits
- Request structure validation
"""
import json
from typing import Any, Callable, Dict, List, Optional, Type, Union
from functools import wraps

from fastapi import HTTPException, Request
from pydantic import BaseModel, ValidationError


class RequestValidator:
    """Validates incoming requests for security and correctness."""
    
    # Maximum allowed content length (10MB)
    MAX_CONTENT_LENGTH = 10 * 1024 * 1024
    
    # Allowed content types
    ALLOWED_CONTENT_TYPES = [
        "application/json",
        "application/x-www-form-urlencoded",
        "multipart/form-data",
        "text/plain"
    ]
    
    # Required headers for API requests
    REQUIRED_API_HEADERS = [
        "content-type"
    ]
    
    def __init__(self):
        self._schemas: Dict[str, Dict] = {}
    
    def validate_content_type(self, content_type: Optional[str]) -> bool:
        """
        Validate Content-Type header.
        
        Args:
            content_type: The Content-Type header value
            
        Returns:
            True if valid
            
        Raises:
            HTTPException: If content type is not allowed
        """
        if not content_type:
            return True  # No content type is OK for GET/DELETE
        
        # Extract main content type (ignore charset)
        main_type = content_type.split(";")[0].strip().lower()
        
        if main_type not in self.ALLOWED_CONTENT_TYPES:
            raise HTTPException(
                status_code=415,
                detail=f"Unsupported Content-Type: {content_type}. "
                       f"Allowed: {', '.join(self.ALLOWED_CONTENT_TYPES)}"
            )
        
        return True
    
    def validate_content_length(self, content_length: Optional[int]) -> bool:
        """
        Validate Content-Length header.
        
        Args:
            content_length: The Content-Length header value
            
        Returns:
            True if valid
            
        Raises:
            HTTPException: If content is too large
        """
        if content_length is None:
            return True
        
        if content_length > self.MAX_CONTENT_LENGTH:
            raise HTTPException(
                status_code=413,
                detail=f"Request body too large. Max: {self.MAX_CONTENT_LENGTH} bytes"
            )
        
        return True
    
    def validate_json_body(self, body: Union[str, bytes]) -> Dict:
        """
        Validate and parse JSON body.
        
        Args:
            body: Raw request body
            
        Returns:
            Parsed JSON as dict
            
        Raises:
            HTTPException: If JSON is invalid
        """
        try:
            if isinstance(body, bytes):
                body = body.decode("utf-8")
            
            # Check for JSON bomb (nested objects)
            if len(body) > 100_000:  # 100KB limit for raw JSON
                raise HTTPException(
                    status_code=413,
                    detail="JSON payload too large"
                )
            
            parsed = json.loads(body)
            
            # Check depth to prevent stack overflow
            if self._get_json_depth(parsed) > 10:
                raise HTTPException(
                    status_code=400,
                    detail="JSON nesting too deep (max 10 levels)"
                )
            
            return parsed
            
        except json.JSONDecodeError as e:
            raise HTTPException(
                status_code=400,
                detail=f"Invalid JSON: {str(e)}"
            )
    
    def _get_json_depth(self, obj: Any, current_depth: int = 0) -> int:
        """Calculate the maximum depth of a JSON object."""
        if current_depth > 10:
            return current_depth
        
        if isinstance(obj, dict):
            if not obj:
                return current_depth
            return max(
                self._get_json_depth(v, current_depth + 1)
                for v in obj.values()
            )
        elif isinstance(obj, list):
            if not obj:
                return current_depth
            return max(
                self._get_json_depth(item, current_depth + 1)
                for item in obj
            )
        else:
            return current_depth
    
    def validate_schema(
        self,
        data: Dict,
        schema: Dict[str, Any],
        strict: bool = False
    ) -> bool:
        """
        Validate data against a JSON schema.
        
        Args:
            data: Data to validate
            schema: Schema definition
            strict: If True, reject unknown fields
            
        Returns:
            True if valid
            
        Raises:
            HTTPException: If validation fails
        """
        errors = []
        
        # Check required fields
        required = schema.get("required", [])
        for field in required:
            if field not in data:
                errors.append(f"Missing required field: {field}")
        
        # Check field types
        properties = schema.get("properties", {})
        for field, value in data.items():
            if field in properties:
                field_schema = properties[field]
                error = self._validate_field(field, value, field_schema)
                if error:
                    errors.append(error)
            elif strict:
                errors.append(f"Unknown field: {field}")
        
        if errors:
            raise HTTPException(
                status_code=400,
                detail={"validation_errors": errors}
            )
        
        return True
    
    def _validate_field(
        self,
        field_name: str,
        value: Any,
        field_schema: Dict
    ) -> Optional[str]:
        """Validate a single field against its schema."""
        field_type = field_schema.get("type")
        
        if field_type == "string":
            if not isinstance(value, str):
                return f"{field_name}: expected string, got {type(value).__name__}"
            
            # Check min/max length
            if "minLength" in field_schema and len(value) < field_schema["minLength"]:
                return f"{field_name}: minimum length is {field_schema['minLength']}"
            
            if "maxLength" in field_schema and len(value) > field_schema["maxLength"]:
                return f"{field_name}: maximum length is {field_schema['maxLength']}"
            
            # Check pattern
            if "pattern" in field_schema:
                import re
                if not re.match(field_schema["pattern"], value):
                    return f"{field_name}: invalid format"
        
        elif field_type == "integer":
            if not isinstance(value, int) or isinstance(value, bool):
                return f"{field_name}: expected integer, got {type(value).__name__}"
            
            if "minimum" in field_schema and value < field_schema["minimum"]:
                return f"{field_name}: minimum value is {field_schema['minimum']}"
            
            if "maximum" in field_schema and value > field_schema["maximum"]:
                return f"{field_name}: maximum value is {field_schema['maximum']}"
        
        elif field_type == "number":
            if not isinstance(value, (int, float)) or isinstance(value, bool):
                return f"{field_name}: expected number, got {type(value).__name__}"
        
        elif field_type == "boolean":
            if not isinstance(value, bool):
                return f"{field_name}: expected boolean, got {type(value).__name__}"
        
        elif field_type == "array":
            if not isinstance(value, list):
                return f"{field_name}: expected array, got {type(value).__name__}"
            
            if "minItems" in field_schema and len(value) < field_schema["minItems"]:
                return f"{field_name}: minimum items is {field_schema['minItems']}"
            
            if "maxItems" in field_schema and len(value) > field_schema["maxItems"]:
                return f"{field_name}: maximum items is {field_schema['maxItems']}"
        
        elif field_type == "object":
            if not isinstance(value, dict):
                return f"{field_name}: expected object, got {type(value).__name__}"
        
        return None


# Global validator instance
request_validator = RequestValidator()


def validate_request(
    max_size: int = 10 * 1024 * 1024,
    allowed_types: Optional[List[str]] = None
):
    """
    Decorator for request validation.
    
    Usage:
        @router.post("/api/data")
        @validate_request(max_size=1024*1024)
        async def create_data(request: Request):
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request: Request = kwargs.get("request") or args[0]
            
            # Validate content type
            content_type = request.headers.get("content-type")
            request_validator.validate_content_type(content_type)
            
            # Validate content length
            content_length = request.headers.get("content-length")
            if content_length:
                request_validator.validate_content_length(int(content_length))
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator


def validate_pydantic(model_class: Type[BaseModel]):
    """
    Decorator to validate request body against a Pydantic model.
    
    Usage:
        @router.post("/api/apps")
        @validate_pydantic(AppCreateRequest)
        async def create_app(data: AppCreateRequest):
            pass
    """
    def decorator(func: Callable) -> Callable:
        @wraps(func)
        async def wrapper(*args, **kwargs):
            request: Request = kwargs.get("request") or args[0]
            
            try:
                body = await request.json()
                validated = model_class(**body)
                kwargs["validated_data"] = validated
            except ValidationError as e:
                raise HTTPException(
                    status_code=422,
                    detail={"validation_errors": e.errors()}
                )
            except json.JSONDecodeError:
                raise HTTPException(
                    status_code=400,
                    detail="Invalid JSON in request body"
                )
            
            return await func(*args, **kwargs)
        
        return wrapper
    return decorator
