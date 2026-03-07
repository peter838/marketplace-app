# ADR 003: Caching Strategy

## Status
Accepted

## Context

The marketplace needs to handle high read traffic with low latency while keeping data fresh.

## Decision

Implemented multi-layer caching:

```
Browser → CDN → Application Cache → Database
```

### Browser Cache
- Static assets: 1 year
- API responses: Varies by endpoint

### CDN Cache (Vercel Edge)
- Cacheable API responses: 60s
- Stale-while-revalidate: 300s

### Application Cache
- In-memory (development): cachetools
- Redis (production): Upstash Redis

### Cache Invalidation
- Time-based: TTL per resource type
- Event-based: Cache keys deleted on updates
- Version-based: Global cache version for major changes

## Consequences

### Positive
- 40-50x performance improvement
- Reduced database load
- Better user experience

### Negative
- Cache invalidation complexity
- Potential stale data issues
- Additional infrastructure (Redis)

## Metrics

| Endpoint | Before | After | Improvement |
|----------|--------|-------|-------------|
| GET /apps | 200ms | 5ms | 40x |
| GET /apps/{id} | 150ms | 3ms | 50x |
