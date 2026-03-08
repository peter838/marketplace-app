# Database Indexing Recommendations

This document provides comprehensive indexing recommendations for the SourceSage Marketplace database to optimize query performance.

## Current Schema Analysis

Based on the marketplace application patterns, here are the recommended indexes:

## Core Tables

### marketplace_apps

```sql
-- Primary query patterns: by status, category, search
CREATE INDEX idx_marketplace_apps_status ON marketplace_apps(status);
CREATE INDEX idx_marketplace_apps_category ON marketplace_apps(category_id);
CREATE INDEX idx_marketplace_apps_status_category ON marketplace_apps(status, category_id);

-- For search queries (using trigram extension)
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX idx_marketplace_apps_name_trgm ON marketplace_apps USING gin(name gin_trgm_ops);
CREATE INDEX idx_marketplace_apps_description_trgm ON marketplace_apps USING gin(short_description gin_trgm_ops);

-- For sorting by created/updated
CREATE INDEX idx_marketplace_apps_created_at ON marketplace_apps(created_at DESC);
CREATE INDEX idx_marketplace_apps_updated_at ON marketplace_apps(updated_at DESC);
CREATE INDEX idx_marketplace_apps_rating ON marketplace_apps(average_rating DESC) WHERE average_rating IS NOT NULL;

-- For featured/popular queries
CREATE INDEX idx_marketplace_apps_featured ON marketplace_apps(is_featured, created_at DESC) WHERE is_featured = true;
CREATE INDEX idx_marketplace_apps_installs ON marketplace_apps(install_count DESC);

-- Composite for common filter + sort
CREATE INDEX idx_marketplace_apps_status_created ON marketplace_apps(status, created_at DESC);
```

### app_categories

```sql
-- For slug lookups (common in URLs)
CREATE UNIQUE INDEX idx_app_categories_slug ON app_categories(slug);

-- For ordering
CREATE INDEX idx_app_categories_order ON app_categories(sort_order, name);
```

### app_installations

```sql
-- Primary lookups by user and app
CREATE INDEX idx_app_installations_user ON app_installations(user_id);
CREATE INDEX idx_app_installations_app ON app_installations(app_id);
CREATE UNIQUE INDEX idx_app_installations_user_app ON app_installations(user_id, app_id);

-- For status queries
CREATE INDEX idx_app_installations_status ON app_installations(status);
CREATE INDEX idx_app_installations_user_status ON app_installations(user_id, status);

-- For time-based queries
CREATE INDEX idx_app_installations_created ON app_installations(created_at DESC);
```

### app_reviews

```sql
-- Primary lookups
CREATE INDEX idx_app_reviews_app ON app_reviews(app_id);
CREATE INDEX idx_app_reviews_user ON app_reviews(user_id);
CREATE UNIQUE INDEX idx_app_reviews_app_user ON app_reviews(app_id, user_id);

-- For rating queries
CREATE INDEX idx_app_reviews_rating ON app_reviews(app_id, rating);

-- For moderation
CREATE INDEX idx_app_reviews_status ON app_reviews(status, created_at DESC);

-- Partial index for featured reviews
CREATE INDEX idx_app_reviews_featured ON app_reviews(app_id, created_at DESC) 
  WHERE status = 'approved';
```

### app_versions

```sql
-- Version lookups
CREATE INDEX idx_app_versions_app ON app_versions(app_id);
CREATE INDEX idx_app_versions_app_status ON app_versions(app_id, status);

-- For latest version queries
CREATE INDEX idx_app_versions_app_created ON app_versions(app_id, created_at DESC);
```

### users (if managed in-app)

```sql
-- Email lookups
CREATE UNIQUE INDEX idx_users_email ON users(email);

-- For search
CREATE INDEX idx_users_name_trgm ON users USING gin(name gin_trgm_ops);

-- For status queries
CREATE INDEX idx_users_status ON users(status, created_at DESC);
```

## Analytics Tables

### app_analytics

```sql
-- Time-series queries
CREATE INDEX idx_app_analytics_app_date ON app_analytics(app_id, date DESC);

-- For aggregations
CREATE INDEX idx_app_analytics_date ON app_analytics(date);

-- Partial index for recent data (hot data)
CREATE INDEX idx_app_analytics_recent ON app_analytics(app_id, date DESC) 
  WHERE date >= CURRENT_DATE - INTERVAL '30 days';
```

### search_queries

```sql
-- For analytics
CREATE INDEX idx_search_queries_time ON search_queries(created_at DESC);
CREATE INDEX idx_search_queries_query ON search_queries(query_text);

-- For popular searches
CREATE INDEX idx_search_queries_count ON search_queries(query_text, result_count);
```

## Audit Tables

### audit_logs

```sql
-- Time-based queries (most common)
CREATE INDEX idx_audit_logs_time ON audit_logs(created_at DESC);

-- Entity lookups
CREATE INDEX idx_audit_logs_entity ON audit_logs(entity_type, entity_id);

-- User activity
CREATE INDEX idx_audit_logs_user ON audit_logs(user_id, created_at DESC);

-- Action type queries
CREATE INDEX idx_audit_logs_action ON audit_logs(action, created_at DESC);

-- Partitioning recommendation for large tables
-- CREATE TABLE audit_logs_2024 PARTITION OF audit_logs 
--   FOR VALUES FROM ('2024-01-01') TO ('2025-01-01');
```

## Background Jobs

### background_jobs

```sql
-- Queue processing
CREATE INDEX idx_background_jobs_status ON background_jobs(status, priority DESC, created_at);

-- For scheduled jobs
CREATE INDEX idx_background_jobs_scheduled ON background_jobs(scheduled_at) 
  WHERE status = 'pending' AND scheduled_at IS NOT NULL;

-- Worker assignment
CREATE INDEX idx_background_jobs_worker ON background_jobs(worker_id, status);
```

## Performance Optimization Indexes

### Covering Indexes

For queries that select specific columns, covering indexes avoid table lookups:

```sql
-- Covering index for app listing queries
CREATE INDEX idx_marketplace_apps_listing ON marketplace_apps(
    status, 
    category_id, 
    created_at DESC
) INCLUDE (name, short_description, icon_url, average_rating, install_count);

-- Covering index for user dashboard
CREATE INDEX idx_app_installations_dashboard ON app_installations(
    user_id, 
    status
) INCLUDE (app_id, installed_version, created_at, updated_at);
```

### BRIN Indexes (for large time-series tables)

For very large tables with time-based data:

```sql
-- BRIN index for audit logs (much smaller than B-tree)
CREATE INDEX idx_audit_logs_brin ON audit_logs USING brin(created_at);

-- BRIN index for analytics
CREATE INDEX idx_app_analytics_brin ON app_analytics USING brin(date);
```

### GIN/GIST Indexes for JSON/Array

```sql
-- For JSONB columns
CREATE INDEX idx_marketplace_apps_metadata ON marketplace_apps USING gin(metadata);

-- For array columns
CREATE INDEX idx_marketplace_apps_tags ON marketplace_apps USING gin(tags);
```

## Maintenance Recommendations

### Regular Maintenance

```sql
-- Update statistics regularly
ANALYZE marketplace_apps;
ANALYZE app_installations;
ANALYZE app_reviews;

-- Reindex periodically (low traffic periods)
REINDEX INDEX CONCURRENTLY idx_marketplace_apps_name_trgm;

-- Vacuum analyze
VACUUM ANALYZE;
```

### Index Monitoring

```sql
-- Find unused indexes (run after representative workload)
SELECT 
    schemaname,
    tablename,
    indexname,
    idx_scan,
    idx_tup_read,
    idx_tup_fetch
FROM pg_stat_user_indexes
WHERE idx_scan = 0
ORDER BY schemaname, tablename, indexname;

-- Find missing indexes (high seq_scan tables)
SELECT 
    schemaname,
    tablename,
    seq_scan,
    seq_tup_read,
    idx_scan,
    n_tup_ins,
    n_tup_upd,
    n_tup_del
FROM pg_stat_user_tables
WHERE seq_scan > 0
ORDER BY seq_tup_read DESC;

-- Index bloat estimation
SELECT 
    schemaname,
    tablename,
    indexname,
    pg_size_pretty(pg_relation_size(indexrelid)) as index_size,
    idx_scan as index_scans
FROM pg_stat_user_indexes
ORDER BY pg_relation_size(indexrelid) DESC;
```

## Migration Script

```sql
-- Run this migration to add all recommended indexes
-- 001_add_performance_indexes.sql

BEGIN;

-- Core indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_status ON marketplace_apps(status);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_category ON marketplace_apps(category_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_status_category ON marketplace_apps(status, category_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_created_at ON marketplace_apps(created_at DESC);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_updated_at ON marketplace_apps(updated_at DESC);

-- Search indexes (requires pg_trgm)
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_marketplace_apps_name_trgm ON marketplace_apps USING gin(name gin_trgm_ops);

-- Installation indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_app_installations_user ON app_installations(user_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_app_installations_app ON app_installations(app_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_app_installations_user_app ON app_installations(user_id, app_id);

-- Review indexes
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_app_reviews_app ON app_reviews(app_id);
CREATE INDEX CONCURRENTLY IF NOT EXISTS idx_app_reviews_app_user ON app_reviews(app_id, user_id);

COMMIT;
```

## Query Optimization Examples

### Before Indexing

```sql
-- Sequential scan, slow on large tables
SELECT * FROM marketplace_apps 
WHERE status = 'active' 
  AND category_id = '123'
ORDER BY created_at DESC
LIMIT 20;
-- Execution time: ~500ms
```

### After Indexing

```sql
-- Index scan, much faster
SELECT * FROM marketplace_apps 
WHERE status = 'active' 
  AND category_id = '123'
ORDER BY created_at DESC
LIMIT 20;
-- Execution time: ~5ms (100x improvement)
```

## Notes

1. **CONCURRENTLY**: Use `CREATE INDEX CONCURRENTLY` in production to avoid table locks
2. **Monitor**: Always monitor index usage after creation
3. **Storage**: Indexes use storage - balance performance vs storage costs
4. **Write Performance**: More indexes = slower writes - test write performance
5. **Partial Indexes**: Use WHERE clauses for indexes on subsets of data
