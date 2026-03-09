# API Documentation

## Base URL

- Development: `http://localhost:8000`
- Staging: `https://staging-marketplace.sourcesage.co`
- Production: `https://marketplace.sourcesage.co`

## Authentication

### JWT Token
Most endpoints require a JWT token in the Authorization header:
```
Authorization: Bearer <your_token>
```

### Admin API Key
Admin endpoints require an API key:
```
Authorization: Bearer <admin_api_key>
X-Request-Signature: <signature> (optional but recommended)
```

### API Key for Third-Party Integrations
Third-party integrations can use API keys:
```
X-API-Key: <api_key>
```

## API Versioning

The API supports versioning via URL prefix:
- Current: `/api/v1/` (default)
- Legacy: `/` (backward compatible)

Version is selected via `Accept-Version` header or URL prefix.

## Endpoints

### Health Checks

#### GET /health
Basic health check.
```json
{
  "status": "healthy",
  "version": "0.2.0",
  "environment": "production"
}
```

#### GET /health/ready
Kubernetes readiness probe.

#### GET /health/live
Kubernetes liveness probe.

#### GET /health/detailed
Detailed health check with all dependencies.
```json
{
  "status": "healthy",
  "timestamp": "2026-03-07T16:00:00Z",
  "checks": {
    "database": {"status": "healthy", "latency_ms": 5},
    "cache": {"status": "healthy", "latency_ms": 2},
    "external_apis": {"status": "healthy"}
  }
}
```

### Batch Operations

#### POST /batch/execute
Execute multiple operations in a single request.

**Request:**
```json
{
  "operations": [
    {"id": "1", "method": "GET", "path": "/marketplace/apps/app-1"},
    {"id": "2", "method": "GET", "path": "/marketplace/apps/app-2"}
  ],
  "sequential": false,
  "continue_on_error": true
}
```

**Response:**
```json
{
  "results": [
    {"id": "1", "status": 200, "body": {...}, "duration_ms": 45},
    {"id": "2", "status": 200, "body": {...}, "duration_ms": 38}
  ],
  "total_duration_ms": 52,
  "success_count": 2,
  "error_count": 0
}
```

**Limits:**
- Maximum 50 operations per batch
- Maximum payload size: 10MB

### Marketplace

#### GET /marketplace/apps
List published apps with filtering and pagination.

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `per_page` (int): Items per page (default: 12, max: 50)
- `category` (string): Filter by category slug
- `search` (string): Search query (max 100 chars)
- `sort_by` (string): Sort by `newest`, `top_rated`, or `most_installed`

**Response:**
```json
{
  "items": [...],
  "total": 100,
  "page": 1,
  "per_page": 12,
  "pages": 9
}
```

#### GET /marketplace/apps/{slug}
Get detailed app information by slug.

#### GET /marketplace/categories
List all app categories with app counts.

### Admin (Requires Authentication)

#### POST /admin/apps
Create a new app.

**Request Body:**
```json
{
  "name": "My App",
  "slug": "my-app",
  "short_description": "Short description",
  "description": "Full description",
  "category_id": "uuid",
  "pricing_type": "free",
  "key_features": ["Feature 1", "Feature 2"]
}
```

#### PUT /admin/apps/{slug}
Update an existing app.

#### DELETE /admin/apps/{slug}
Delete an app.

**Requires:** Request signature in production
```
X-Request-Signature: <timestamp>:<signature>
```

#### PATCH /admin/apps/{slug}/publish
Publish an app.

#### PATCH /admin/apps/{slug}/unpublish
Unpublish an app.

#### POST /admin/generate-signature
Generate a request signature for admin operations.

### Metrics

#### GET /metrics
Prometheus-compatible metrics endpoint.

**Response:** Plain text in Prometheus exposition format
```
# HELP marketplace_requests_total Total requests
# TYPE marketplace_requests_total counter
marketplace_requests_total{method="GET",endpoint="/health",status_code="200"} 1024

# HELP marketplace_request_latency_seconds Request latency
# TYPE marketplace_request_latency_seconds histogram
marketplace_request_latency_seconds_bucket{le="0.1"} 950
```

## Error Responses

All errors follow this format:
```json
{
  "error": "Error message",
  "error_code": "ERROR_CODE",
  "request_id": "abc123",
  "details": {}
}
```

**Error Codes:**
- `INVALID_REQUEST`: Malformed request
- `UNAUTHORIZED`: Authentication required
- `FORBIDDEN`: Permission denied
- `NOT_FOUND`: Resource not found
- `RATE_LIMITED`: Too many requests
- `VALIDATION_ERROR`: Input validation failed
- `INTERNAL_ERROR`: Server error

**Status Codes:**
- 200: Success
- 201: Created
- 400: Bad Request
- 401: Unauthorized
- 403: Forbidden
- 404: Not Found
- 422: Validation Error
- 429: Rate Limited
- 500: Internal Server Error
- 503: Service Unavailable

## Rate Limiting

- Public endpoints: 100 requests/minute
- Admin endpoints: 30 requests/minute
- Batch operations: 10 requests/minute

Rate limit headers are included in responses:
```
X-RateLimit-Limit: 100
X-RateLimit-Remaining: 95
X-RateLimit-Reset: 1640995200
```

## Security Headers

All responses include these security headers:
- `X-Content-Type-Options: nosniff`
- `X-Frame-Options: DENY`
- `X-XSS-Protection: 1; mode=block`
- `Referrer-Policy: strict-origin-when-cross-origin`
- `Content-Security-Policy: ...`
- `Strict-Transport-Security: max-age=31536000` (production only)

## Request ID

Each request is assigned a unique ID:
- Passed via `X-Request-ID` header
- Returned in response headers
- Included in error responses
- Used for tracing and debugging

## Pagination

List endpoints use cursor-based or offset pagination:

**Offset Pagination:**
```
GET /marketplace/apps?page=2&per_page=20
```

**Response:**
```json
{
  "items": [...],
  "total": 100,
  "page": 2,
  "per_page": 20,
  "pages": 5,
  "has_next": true,
  "has_prev": true
}
```

## Webhooks

### Signature Verification

Webhooks include a signature header:
```
X-Webhook-Signature: sha256=<signature>
```

Verify using:
```python
import hmac
import hashlib

expected = hmac.new(
    webhook_secret.encode(),
    payload.encode(),
    hashlib.sha256
).hexdigest()

if not hmac.compare_digest(f"sha256={expected}", signature):
    raise ValueError("Invalid signature")
```

## SDK Examples

### JavaScript/TypeScript
```typescript
// Initialize client
const client = new MarketplaceClient({
  baseURL: 'https://marketplace.sourcesage.co',
  apiKey: 'your-api-key'
});

// List apps
const apps = await client.apps.list({
  category: 'productivity',
  page: 1
});

// Batch operations
const results = await client.batch.execute([
  { id: '1', method: 'GET', path: '/marketplace/apps/app-1' },
  { id: '2', method: 'GET', path: '/marketplace/apps/app-2' }
]);
```

### Python
```python
from marketplace import Client

client = Client(api_key="your-api-key")

# List apps
apps = client.apps.list(category="productivity")

# Batch operations
results = client.batch.execute([
    {"id": "1", "method": "GET", "path": "/marketplace/apps/app-1"},
    {"id": "2", "method": "GET", "path": "/marketplace/apps/app-2"}
])
```

## Changelog

### v0.2.0 (2026-03-07)
- Added batch operations endpoint
- Added Prometheus metrics endpoint
- Added distributed tracing support
- Added IP allowlist for admin endpoints
- Enhanced rate limiting with user-based limits

### v0.1.0 (2026-03-01)
- Initial API release
- Basic marketplace endpoints
- Admin operations
- Health checks
