"""
Postman Collection Generator

Generates comprehensive Postman collections from FastAPI routes.
"""
import json
from typing import Dict, List, Any, Optional
from dataclasses import dataclass, asdict

from fastapi import FastAPI
from fastapi.routing import APIRoute


@dataclass
class PostmanVariable:
    """Postman environment variable."""
    key: str
    value: str
    type: str = "string"


@dataclass
class PostmanHeader:
    """Postman request header."""
    key: str
    value: str
    type: str = "text"


@dataclass
class PostmanRequest:
    """Postman request definition."""
    method: str
    header: List[PostmanHeader]
    url: Dict[str, Any]
    description: Optional[str] = None
    body: Optional[Dict[str, Any]] = None


@dataclass
class PostmanItem:
    """Postman collection item (request or folder)."""
    name: str
    request: Optional[PostmanRequest] = None
    item: Optional[List["PostmanItem"]] = None


@dataclass
class PostmanCollection:
    """Postman collection definition."""
    info: Dict[str, str]
    item: List[PostmanItem]
    variable: List[PostmanVariable]


class PostmanGenerator:
    """
    Generate Postman collections from FastAPI applications.
    
    Features:
    - Automatic route discovery
    - Request examples from route definitions
    - Environment variables
    - Organized folders by tag
    """
    
    def __init__(self, app: FastAPI, base_url: str = "{{base_url}}"):
        self.app = app
        self.base_url = base_url
    
    def generate(
        self,
        name: str = "API Collection",
        description: str = "Generated from FastAPI",
    ) -> Dict[str, Any]:
        """Generate Postman collection."""
        # Group routes by tag
        routes_by_tag: Dict[str, List[APIRoute]] = {}
        
        for route in self.app.routes:
            if isinstance(route, APIRoute):
                tag = route.tags[0] if route.tags else "default"
                if tag not in routes_by_tag:
                    routes_by_tag[tag] = []
                routes_by_tag[tag].append(route)
        
        # Build collection items
        items = []
        for tag, routes in sorted(routes_by_tag.items()):
            folder_items = []
            for route in routes:
                item = self._route_to_item(route)
                if item:
                    folder_items.append(item)
            
            if folder_items:
                items.append(PostmanItem(
                    name=tag.capitalize(),
                    item=folder_items,
                ))
        
        # Build collection
        collection = PostmanCollection(
            info={
                "_postman_id": "generated",
                "name": name,
                "description": description,
                "schema": "https://schema.getpostman.com/json/collection/v2.1.0/collection.json",
            },
            item=items,
            variable=[
                PostmanVariable("base_url", "http://localhost:8000"),
                PostmanVariable("api_key", "your-api-key-here"),
                PostmanVariable("auth_token", "your-auth-token-here"),
            ],
        )
        
        return self._to_dict(collection)
    
    def _route_to_item(self, route: APIRoute) -> Optional[PostmanItem]:
        """Convert FastAPI route to Postman item."""
        # Get route info
        path = route.path
        methods = list(route.methods)
        
        if not methods or methods == ["HEAD"]:
            return None
        
        method = methods[0] if methods[0] != "HEAD" else methods[1] if len(methods) > 1 else "GET"
        
        # Build URL
        url = {
            "raw": f"{self.base_url}{path}",
            "host": [self.base_url],
            "path": path.strip("/").split("/"),
        }
        
        # Add path parameters
        if route.param_convertors:
            url["variable"] = [
                {"key": name, "value": f"example-{name}"}
                for name in route.param_convertors.keys()
            ]
        
        # Build headers
        headers = [
            PostmanHeader("Content-Type", "application/json"),
            PostmanHeader("Accept", "application/json"),
        ]
        
        # Add auth header if route requires auth
        if self._requires_auth(route):
            headers.append(PostmanHeader("Authorization", "Bearer {{auth_token}}"))
        
        # Build body for POST/PUT/PATCH
        body = None
        if method in ("POST", "PUT", "PATCH"):
            body = self._generate_body(route)
        
        request = PostmanRequest(
            method=method,
            header=headers,
            url=url,
            description=route.description or route.summary,
            body=body,
        )
        
        return PostmanItem(
            name=route.name or f"{method} {path}",
            request=request,
        )
    
    def _requires_auth(self, route: APIRoute) -> bool:
        """Check if route requires authentication."""
        # Check for auth dependencies
        for dep in route.dependencies:
            if hasattr(dep, 'dependency') and dep.dependency:
                dep_name = getattr(dep.dependency, '__name__', str(dep.dependency))
                if 'auth' in dep_name.lower() or 'user' in dep_name.lower():
                    return True
        return False
    
    def _generate_body(self, route: APIRoute) -> Optional[Dict[str, Any]]:
        """Generate example request body."""
        # Try to get request model from signature
        if route.body_field:
            model = route.body_field.type_
            if hasattr(model, 'model_json_schema'):
                schema = model.model_json_schema()
                example = self._schema_to_example(schema)
                return {
                    "mode": "raw",
                    "raw": json.dumps(example, indent=2),
                    "options": {
                        "raw": {"language": "json"}
                    }
                }
        
        return None
    
    def _schema_to_example(self, schema: Dict[str, Any]) -> Any:
        """Convert JSON schema to example object."""
        if "properties" in schema:
            example = {}
            for prop_name, prop_schema in schema["properties"].items():
                example[prop_name] = self._get_example_value(prop_schema)
            return example
        return {}
    
    def _get_example_value(self, schema: Dict[str, Any]) -> Any:
        """Get example value for a schema property."""
        prop_type = schema.get("type", "string")
        
        if prop_type == "string":
            if "enum" in schema:
                return schema["enum"][0]
            if schema.get("format") == "email":
                return "user@example.com"
            if schema.get("format") == "date":
                return "2024-01-01"
            if schema.get("format") == "date-time":
                return "2024-01-01T00:00:00Z"
            return f"example_{schema.get('title', 'string')}"
        
        elif prop_type == "integer":
            return schema.get("default", 0)
        
        elif prop_type == "number":
            return schema.get("default", 0.0)
        
        elif prop_type == "boolean":
            return schema.get("default", False)
        
        elif prop_type == "array":
            if "items" in schema:
                return [self._get_example_value(schema["items"])]
            return []
        
        elif prop_type == "object":
            if "properties" in schema:
                return self._schema_to_example(schema)
            return {}
        
        return None
    
    def _to_dict(self, obj: Any) -> Any:
        """Convert dataclass to dictionary."""
        if hasattr(obj, '__dataclass_fields__'):
            result = {}
            for key, value in asdict(obj).items():
                result[key] = self._to_dict(value)
            return result
        elif isinstance(obj, list):
            return [self._to_dict(item) for item in obj]
        elif isinstance(obj, dict):
            return {k: self._to_dict(v) for k, v in obj.items()}
        return obj
    
    def export_to_file(self, filename: str, **kwargs) -> None:
        """Export collection to JSON file."""
        collection = self.generate(**kwargs)
        with open(filename, "w") as f:
            json.dump(collection, f, indent=2)
        print(f"Postman collection exported to {filename}")


def generate_postman_collection(
    app: FastAPI,
    filename: str = "postman_collection.json",
    base_url: str = "{{base_url}}",
) -> None:
    """
    Generate and export Postman collection for FastAPI app.
    
    Usage:
        from app.main import app
        generate_postman_collection(app, "api_collection.json")
    """
    generator = PostmanGenerator(app, base_url)
    generator.export_to_file(filename)
