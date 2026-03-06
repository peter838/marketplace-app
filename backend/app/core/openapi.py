"""
OpenAPI schema customization and documentation enhancements.
"""
from fastapi import FastAPI
from fastapi.openapi.utils import get_openapi

from app.core.config import settings


def custom_openapi(app: FastAPI):
    """Generate custom OpenAPI schema with enhanced documentation."""
    if app.openapi_schema:
        return app.openapi_schema
    
    openapi_schema = get_openapi(
        title=settings.PROJECT_NAME,
        version=settings.VERSION,
        description="""
        # SourceSage App Marketplace API
        
        A serverless platform for third-party app integrations built on top of SourceSage marketplace.
        
        ## Features
        
        - **App Discovery**: Browse and search available apps
        - **App Management**: Install, configure, and manage apps
        - **Admin Operations**: CRUD operations for marketplace administrators
        - **Analytics**: Track app usage and performance
        
        ## Authentication
        
        The API uses API key authentication for admin endpoints. Include your API key in the 
        `X-API-Key` header.
        
        ## Rate Limiting
        
        API requests are rate-limited to ensure fair usage:
        - Public endpoints: 100 requests per minute
        - Authenticated endpoints: 1000 requests per minute
        
        ## Error Handling
        
        All errors follow a consistent format:
        ```json
        {
          "error": "Error message",
          "error_code": "ERROR_CODE",
          "request_id": "abc123"
        }
        ```
        
        ## Pagination
        
        List endpoints support pagination using `page` and `size` parameters:
        ```
        GET /api/v1/marketplace/apps?page=1&size=20
        ```
        
        Response includes pagination metadata in headers:
        - `X-Total-Count`: Total number of items
        - `X-Page`: Current page number
        - `X-Per-Page`: Items per page
        """,
        routes=app.routes,
    )
    
    # Add security schemes
    openapi_schema["components"]["securitySchemes"] = {
        "ApiKeyAuth": {
            "type": "apiKey",
            "in": "header",
            "name": "X-API-Key",
            "description": "API key for admin operations",
        },
        "BearerAuth": {
            "type": "http",
            "scheme": "bearer",
            "bearerFormat": "JWT",
            "description": "JWT token for user authentication",
        },
    }
    
    # Add servers
    openapi_schema["servers"] = [
        {
            "url": "https://api.sourcesage.co",
            "description": "Production server",
        },
        {
            "url": "https://staging-api.sourcesage.co",
            "description": "Staging server",
        },
        {
            "url": "http://localhost:8000",
            "description": "Local development",
        },
    ]
    
    # Add tags with descriptions
    openapi_schema["tags"] = [
        {
            "name": "Marketplace",
            "description": "Public marketplace operations for browsing and discovering apps",
        },
        {
            "name": "Admin",
            "description": "Administrative operations for managing marketplace apps (requires authentication)",
        },
        {
            "name": "Health",
            "description": "Health check and monitoring endpoints",
        },
    ]
    
    # Add external documentation
    openapi_schema["externalDocs"] = {
        "description": "Find more info here",
        "url": "https://docs.sourcesage.co/api",
    }
    
    # Add contact info
    openapi_schema["info"]["contact"] = {
        "name": "SourceSage Support",
        "email": "support@sourcesage.co",
        "url": "https://sourcesage.co/support",
    }
    
    # Add license
    openapi_schema["info"]["license"] = {
        "name": "MIT",
        "url": "https://opensource.org/licenses/MIT",
    }
    
    app.openapi_schema = openapi_schema
    return app.openapi_schema


def setup_openapi(app: FastAPI) -> None:
    """Configure OpenAPI for the application."""
    app.openapi = lambda: custom_openapi(app)
