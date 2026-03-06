-- Migration: Add analytics tables for app marketplace
-- Created: 2026-03-07

-- App events table for tracking user interactions
CREATE TABLE IF NOT EXISTS app_events (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    event_type VARCHAR(50) NOT NULL,
    app_slug VARCHAR(100) REFERENCES apps(slug) ON DELETE SET NULL,
    user_id VARCHAR(100),
    session_id VARCHAR(100),
    metadata JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- Indexes for common queries
    CONSTRAINT valid_event_type CHECK (event_type IN (
        'app_view',
        'app_install',
        'app_uninstall',
        'search',
        'category_view',
        'sort_usage',
        'admin_login',
        'admin_create_app',
        'admin_update_app',
        'admin_delete_app',
        'admin_publish_app',
        'admin_unpublish_app'
    ))
);

-- Performance metrics table
CREATE TABLE IF NOT EXISTS performance_metrics (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    metric_name VARCHAR(100) NOT NULL,
    value DOUBLE PRECISION NOT NULL,
    unit VARCHAR(20) NOT NULL,
    labels JSONB DEFAULT '{}',
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

-- App analytics summary (materialized view for fast queries)
CREATE MATERIALIZED VIEW IF NOT EXISTS app_analytics_summary AS
SELECT 
    a.slug,
    a.name,
    COUNT(DISTINCT CASE WHEN ae.event_type = 'app_view' THEN ae.session_id END) as unique_views_24h,
    COUNT(CASE WHEN ae.event_type = 'app_view' AND ae.created_at > NOW() - INTERVAL '24 hours' THEN 1 END) as views_24h,
    COUNT(CASE WHEN ae.event_type = 'app_install' AND ae.created_at > NOW() - INTERVAL '24 hours' THEN 1 END) as installs_24h,
    COUNT(CASE WHEN ae.event_type = 'app_install' THEN 1 END) as total_installs,
    MAX(ae.created_at) as last_event_at
FROM apps a
LEFT JOIN app_events ae ON a.slug = ae.app_slug
WHERE ae.created_at > NOW() - INTERVAL '30 days' OR ae.created_at IS NULL
GROUP BY a.slug, a.name;

-- Create indexes for performance
CREATE INDEX IF NOT EXISTS idx_app_events_event_type ON app_events(event_type);
CREATE INDEX IF NOT EXISTS idx_app_events_app_slug ON app_events(app_slug);
CREATE INDEX IF NOT EXISTS idx_app_events_created_at ON app_events(created_at);
CREATE INDEX IF NOT EXISTS idx_app_events_session_id ON app_events(session_id);
CREATE INDEX IF NOT EXISTS idx_app_events_user_id ON app_events(user_id);

CREATE INDEX IF NOT EXISTS idx_performance_metrics_name ON performance_metrics(metric_name);
CREATE INDEX IF NOT EXISTS idx_performance_metrics_created_at ON performance_metrics(created_at);

-- Create index for JSONB metadata queries
CREATE INDEX IF NOT EXISTS idx_app_events_metadata ON app_events USING GIN(metadata);
CREATE INDEX IF NOT EXISTS idx_performance_metrics_labels ON performance_metrics USING GIN(labels);

-- Function to refresh materialized view
CREATE OR REPLACE FUNCTION refresh_app_analytics_summary()
RETURNS void AS $$
BEGIN
    REFRESH MATERIALIZED VIEW CONCURRENTLY app_analytics_summary;
END;
$$ LANGUAGE plpgsql;

-- App ratings and reviews table (for future use)
CREATE TABLE IF NOT EXISTS app_reviews (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    app_slug VARCHAR(100) NOT NULL REFERENCES apps(slug) ON DELETE CASCADE,
    user_id VARCHAR(100) NOT NULL,
    rating INTEGER NOT NULL CHECK (rating >= 1 AND rating <= 5),
    review_text TEXT,
    is_verified BOOLEAN DEFAULT FALSE,
    helpful_count INTEGER DEFAULT 0,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    updated_at TIMESTAMP WITH TIME ZONE DEFAULT NOW(),
    
    -- One review per user per app
    UNIQUE(app_slug, user_id)
);

CREATE INDEX IF NOT EXISTS idx_app_reviews_app_slug ON app_reviews(app_slug);
CREATE INDEX IF NOT EXISTS idx_app_reviews_user_id ON app_reviews(user_id);
CREATE INDEX IF NOT EXISTS idx_app_reviews_rating ON app_reviews(rating);
CREATE INDEX IF NOT EXISTS idx_app_reviews_created_at ON app_reviews(created_at);

-- Trigger to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER update_app_reviews_updated_at
    BEFORE UPDATE ON app_reviews
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- Webhook events table (for future integrations)
CREATE TABLE IF NOT EXISTS webhook_events (
    id UUID DEFAULT gen_random_uuid() PRIMARY KEY,
    app_slug VARCHAR(100) NOT NULL REFERENCES apps(slug) ON DELETE CASCADE,
    event_type VARCHAR(50) NOT NULL,
    payload JSONB NOT NULL,
    status VARCHAR(20) DEFAULT 'pending' CHECK (status IN ('pending', 'delivered', 'failed')),
    retry_count INTEGER DEFAULT 0,
    last_error TEXT,
    delivered_at TIMESTAMP WITH TIME ZONE,
    created_at TIMESTAMP WITH TIME ZONE DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_webhook_events_app_slug ON webhook_events(app_slug);
CREATE INDEX IF NOT EXISTS idx_webhook_events_status ON webhook_events(status);
CREATE INDEX IF NOT EXISTS idx_webhook_events_created_at ON webhook_events(created_at);

-- Add analytics columns to existing apps table
ALTER TABLE apps 
    ADD COLUMN IF NOT EXISTS view_count INTEGER DEFAULT 0,
    ADD COLUMN IF NOT EXISTS install_count INTEGER DEFAULT 0,
    ADD COLUMN IF NOT EXISTS last_viewed_at TIMESTAMP WITH TIME ZONE,
    ADD COLUMN IF NOT EXISTS last_installed_at TIMESTAMP WITH TIME ZONE;

CREATE INDEX IF NOT EXISTS idx_apps_view_count ON apps(view_count DESC);
CREATE INDEX IF NOT EXISTS idx_apps_install_count ON apps(install_count DESC);

-- Add featured apps ordering
ALTER TABLE apps 
    ADD COLUMN IF NOT EXISTS featured_order INTEGER DEFAULT NULL;

CREATE INDEX IF NOT EXISTS idx_apps_featured_order ON apps(featured_order) WHERE featured_order IS NOT NULL;

-- Comments for documentation
COMMENT ON TABLE app_events IS 'Tracks user interactions with apps and marketplace';
COMMENT ON TABLE performance_metrics IS 'Stores application performance metrics';
COMMENT ON TABLE app_reviews IS 'User reviews and ratings for apps';
COMMENT ON TABLE webhook_events IS 'Outgoing webhook events for app integrations';
COMMENT ON MATERIALIZED VIEW app_analytics_summary IS 'Aggregated analytics data for fast querying';
