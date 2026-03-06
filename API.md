# API Documentation

## Base URL

- Development: `http://localhost:8000`
- Production: `https://your-domain.vercel.app`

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

### Marketplace

#### GET /marketplace/apps
List published apps with filtering and pagination.

**Query Parameters:**
- `page` (int): Page number (default: 1)
- `per_page` (int): Items per page (default: 12, max: 50)
- `category` (string): Filter by category slug
- `search` (string): Search query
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

#### PATCH /admin/apps/{slug}/publish
Publish an app.

#### PATCH /admin/apps/{slug}/unpublish
Unpublish an app.

#### POST /admin/generate-signature
Generate a request signature for admin operations.

### Metrics

#### GET /metrics
Prometheus-compatible metrics endpoint.

## Error Responses

All errors follow this format:
```json
{
  "error": "Error message",
  "request_id": "abc123"
}
```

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

## Rate Limiting

- Public endpoints: 100 requests/minute
- Admin endpoints: 30 requests/minute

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
