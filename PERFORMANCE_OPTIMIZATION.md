# Performance Optimization Guide

## Overview

This guide provides comprehensive performance optimization strategies for the App Marketplace platform.

## ⚡ Backend Optimizations

### Database Query Optimization

1. **Query Analysis and Indexing**:
```python
from app.core.db_optimizer import QueryOptimizer

# Analyze slow queries
optimizer = QueryOptimizer()
slow_queries = await optimizer.find_slow_queries(min_duration_ms=100)

# Auto-generate index recommendations
for query in slow_queries:
    recommendation = optimizer.suggest_index(query)
    print(f"Suggested index: {recommendation}")
```

2. **Connection Pool Tuning**:
```python
# Optimal pool settings for production
DB_POOL_CONFIG = {
    "min_size": 10,          # Minimum connections
    "max_size": 50,          # Maximum connections
    "max_idle": 600,         # Max idle time (seconds)
    "max_lifetime": 1800,    # Max connection lifetime
    "command_timeout": 60,   # Query timeout
}
```

3. **Query Result Caching**:
```python
from app.core.cache import cached

@cached(ttl=300, key_prefix="apps_list")
async def get_apps_list(filters: dict) -> list:
    # Expensive query
    return await db.query(...)
```

### Async Optimization Patterns

1. **Concurrent Data Fetching**:
```python
async def get_app_details_concurrent(app_id: str):
    app_task = get_app(app_id)
    reviews_task = get_reviews(app_id)
    stats_task = get_stats(app_id)
    
    app, reviews, stats = await asyncio.gather(
        app_task, reviews_task, stats_task
    )
    
    return {**app, "reviews": reviews, "stats": stats}
```

2. **Batch Processing**:
```python
async def batch_update_apps(updates: list):
    # Process in chunks of 100
    chunk_size = 100
    for i in range(0, len(updates), chunk_size):
        chunk = updates[i:i + chunk_size]
        await asyncio.gather(*[
            update_app(app) for app in chunk
        ])
```

### Memory Optimization

1. **Streaming Responses**:
```python
from fastapi.responses import StreamingResponse

async def stream_large_dataset():
    async def generate():
        async for batch in db.iter_batches(batch_size=1000):
            yield json.dumps(batch) + "\n"
    
    return StreamingResponse(
        generate(),
        media_type="application/x-ndjson"
    )
```

2. **Generator-based Pagination**:
```python
async def paginated_apps_generator(page_size: int = 100):
    offset = 0
    while True:
        batch = await get_apps_batch(offset, page_size)
        if not batch:
            break
        for app in batch:
            yield app
        offset += page_size
```

## 🚀 Frontend Optimizations

### Bundle Optimization

1. **Tree Shaking Configuration**:
```javascript
// vite.config.ts
export default defineConfig({
  build: {
    rollupOptions: {
      output: {
        manualChunks: {
          vendor: ['react', 'react-dom'],
          ui: ['@headlessui/react', '@heroicons/react'],
          utils: ['lodash-es', 'date-fns'],
        },
      },
    },
    chunkSizeWarningLimit: 500,
  },
});
```

2. **Dynamic Imports with Preloading**:
```typescript
// Preload critical routes
const AdminDashboard = lazy(() => import('./pages/admin/AdminDashboard'));

// Preload on hover
const preloadAdmin = () => {
  const AdminDashboard = import('./pages/admin/AdminDashboard');
};

<Link to="/admin" onMouseEnter={preloadAdmin}>Admin</Link>
```

### Rendering Optimizations

1. **Virtual Scrolling for Large Lists**:
```typescript
import { VirtualList } from './components/VirtualList';

function AppList({ apps }: { apps: App[] }) {
  return (
    <VirtualList
      items={apps}
      itemHeight={200}
      renderItem={(app) => <AppCard app={app} />}
      overscan={5}
    />
  );
}
```

2. **Memoization Strategy**:
```typescript
// Component memoization
const AppCard = memo(function AppCard({ app }: { app: App }) {
  return (
    // Render logic
  );
}, (prev, next) => {
  // Custom comparison
  return prev.app.id === next.app.id &&
         prev.app.updated_at === next.app.updated_at;
});

// Expensive computation memoization
const useFilteredApps = (apps: App[], filter: string) => {
  return useMemo(() => {
    return apps.filter(app =>
      app.name.toLowerCase().includes(filter.toLowerCase())
    );
  }, [apps, filter]);
};
```

### Image Optimization

1. **Responsive Images**:
```typescript
function OptimizedImage({ src, alt }: { src: string; alt: string }) {
  return (
    <img
      src={src}
      alt={alt}
      loading="lazy"
      decoding="async"
      srcSet={`
        ${src}?w=320 320w,
        ${src}?w=640 640w,
        ${src}?w=960 960w
      `}
      sizes="(max-width: 640px) 320px, (max-width: 960px) 640px, 960px"
    />
  );
}
```

2. **Image CDN Integration**:
```typescript
const getOptimizedImageUrl = (
  url: string,
  options: { width?: number; quality?: number; format?: string }
) => {
  const params = new URLSearchParams();
  if (options.width) params.set('w', options.width.toString());
  if (options.quality) params.set('q', options.quality.toString());
  if (options.format) params.set('fm', options.format);
  
  return `${CDN_BASE_URL}/${url}?${params.toString()}`;
};
```

### State Management Optimization

1. **Selective Subscriptions**:
```typescript
// Only re-render when specific field changes
const appName = useMarketplaceStore(
  state => state.selectedApp?.name
);

// Use shallow comparison for objects
const filters = useMarketplaceStore(
  state => state.filters,
  shallow
);
```

2. **State Splitting**:
```typescript
// Separate stores for different domains
const useAuthStore = create(...);
const useAppsStore = create(...);
const useUIStore = create(...);
```

## 🔄 Caching Strategies

### Multi-Layer Caching

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: Browser Cache                                      │
│ - Static assets (JS, CSS, images)                          │
│ - Cache-Control: public, max-age=31536000                  │
├─────────────────────────────────────────────────────────────┤
│ Layer 2: CDN Cache                                          │
│ - Vercel Edge Network                                       │
│ - Geographic distribution                                   │
├─────────────────────────────────────────────────────────────┤
│ Layer 3: Application Cache                                  │
│ - In-memory (cachetools)                                    │
│ - Redis for distributed caching                             │
├─────────────────────────────────────────────────────────────┤
│ Layer 4: Database Cache                                     │
│ - PostgreSQL query cache                                    │
│ - Materialized views                                        │
└─────────────────────────────────────────────────────────────┘
```

### Cache Invalidation Patterns

1. **Time-Based Invalidation**:
```python
@cached(ttl=3600)  # 1 hour
async def get_popular_apps():
    return await db.query(...)
```

2. **Event-Based Invalidation**:
```python
async def update_app(app_id: str, data: dict):
    result = await db.update(app_id, data)
    
    # Invalidate related caches
    await cache.delete(f"app:{app_id}")
    await cache.delete_pattern("apps:list:*")
    await cache.delete("popular_apps")
    
    return result
```

3. **Version-Based Caching**:
```python
CACHE_VERSION = "v2"

@cached(key_prefix=f"apps:{CACHE_VERSION}")
async def get_apps():
    return await db.query(...)

# To invalidate all app caches, increment version
```

## 📊 Performance Monitoring

### Key Metrics

| Metric | Target | Alert Threshold |
|--------|--------|-----------------|
| First Contentful Paint (FCP) | < 1.8s | > 3s |
| Largest Contentful Paint (LCP) | < 2.5s | > 4s |
| Time to Interactive (TTI) | < 3.8s | > 7s |
| Cumulative Layout Shift (CLS) | < 0.1 | > 0.25 |
| First Input Delay (FID) | < 100ms | > 300ms |
| API Response Time (p95) | < 200ms | > 500ms |
| API Response Time (p99) | < 500ms | > 1s |

### Real User Monitoring (RUM)

```typescript
// utils/performance.ts
export const initPerformanceMonitoring = () => {
  // Core Web Vitals
  getCLS(console.log);
  getFID(console.log);
  getFCP(console.log);
  getLCP(console.log);
  getTTFB(console.log);
  
  // Custom metrics
  performance.mark('app-init');
  
  // Send to analytics
  window.addEventListener('load', () => {
    const navigation = performance.getEntriesByType('navigation')[0];
    
    analytics.track('Performance', {
      dns: navigation.domainLookupEnd - navigation.domainLookupStart,
      connect: navigation.connectEnd - navigation.connectStart,
      ttfb: navigation.responseStart - navigation.requestStart,
      download: navigation.responseEnd - navigation.responseStart,
      domInteractive: navigation.domInteractive,
      domComplete: navigation.domComplete,
    });
  });
};
```

## 🧪 Load Testing

### K6 Load Testing Script

```javascript
// load-tests/marketplace.js
import http from 'k6/http';
import { check, sleep } from 'k6';

export const options = {
  stages: [
    { duration: '2m', target: 100 },   // Ramp up
    { duration: '5m', target: 100 },   // Steady state
    { duration: '2m', target: 200 },   // Spike
    { duration: '5m', target: 200 },   // Sustained load
    { duration: '2m', target: 0 },     // Ramp down
  ],
  thresholds: {
    http_req_duration: ['p(95)<200', 'p(99)<500'],
    http_req_failed: ['rate<0.01'],
  },
};

export default function () {
  // Test homepage
  const res = http.get('https://api.sourcesage.co/marketplace/apps');
  
  check(res, {
    'status is 200': (r) => r.status === 200,
    'response time < 200ms': (r) => r.timings.duration < 200,
  });
  
  sleep(1);
}
```

### Running Load Tests

```bash
# Install k6
brew install k6

# Run load test
k6 run load-tests/marketplace.js

# Run with custom parameters
k6 run --env API_URL=https://staging-api.sourcesage.co load-tests/marketplace.js
```

## 🚀 Deployment Optimizations

### Vercel Configuration

```json
{
  "version": 2,
  "builds": [
    {
      "src": "frontend/package.json",
      "use": "@vercel/static-build",
      "config": {
        "distDir": "dist"
      }
    },
    {
      "src": "backend/app/main.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/api/(.*)",
      "dest": "backend/app/main.py"
    },
    {
      "src": "/(.*)",
      "dest": "frontend/dist/$1"
    }
  ],
  "headers": [
    {
      "source": "/static/(.*)",
      "headers": [
        {
          "key": "Cache-Control",
          "value": "public, max-age=31536000, immutable"
        }
      ]
    }
  ]
}
```

### Edge Functions

```typescript
// middleware.ts (Next.js/Vercel Edge)
import { NextResponse } from 'next/server';

export const config = {
  matcher: ['/api/:path*'],
};

export default async function middleware(request: Request) {
  // Add edge caching headers
  const response = NextResponse.next();
  
  response.headers.set(
    'Cache-Control',
    'public, s-maxage=60, stale-while-revalidate=300'
  );
  
  return response;
}
```

## 📈 Performance Budgets

```javascript
// budgets.json
{
  "budgets": [
    {
      "path": "/*",
      "resourceSizes": [
        { "resourceType": "script", "budget": 300 },
        { "resourceType": "stylesheet", "budget": 50 },
        { "resourceType": "image", "budget": 500 },
        { "resourceType": "font", "budget": 100 }
      ],
      "timings": [
        { "metric": "first-contentful-paint", "budget": 1800 },
        { "metric": "interactive", "budget": 3800 }
      ]
    }
  ]
}
```
