-- ============================================================================
-- Database Row-Level Security (RLS) Policies for SourceSage Marketplace
-- ============================================================================
-- 
-- This file documents the recommended RLS policies for the Supabase database.
-- These policies ensure data access is properly restricted at the database level.
--
-- To apply these policies:
-- 1. Connect to your Supabase SQL Editor
-- 2. Run these commands in order
-- 3. Verify policies are active with: SELECT * FROM pg_policies;
--
-- ============================================================================

-- Enable RLS on all tables
ALTER TABLE apps ENABLE ROW LEVEL SECURITY;
ALTER TABLE categories ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_installs ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_ratings ENABLE ROW LEVEL SECURITY;
ALTER TABLE app_analytics ENABLE ROW LEVEL SECURITY;
ALTER TABLE api_keys ENABLE ROW LEVEL SECURITY;
ALTER TABLE audit_logs ENABLE ROW LEVEL SECURITY;

-- ============================================================================
-- APPS TABLE POLICIES
-- ============================================================================

-- Allow anyone to read published apps
CREATE POLICY "Allow public read of published apps"
ON apps FOR SELECT
USING (status = 'published');

-- Allow admins to read all apps
CREATE POLICY "Allow admin read all apps"
ON apps FOR SELECT
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

-- Allow admins to insert apps
CREATE POLICY "Allow admin insert apps"
ON apps FOR INSERT
TO authenticated
WITH CHECK (
    auth.jwt() ->> 'role' = 'admin'
);

-- Allow admins to update apps
CREATE POLICY "Allow admin update apps"
ON apps FOR UPDATE
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

-- Allow admins to delete apps
CREATE POLICY "Allow admin delete apps"
ON apps FOR DELETE
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

-- Allow app owners to update their own apps
CREATE POLICY "Allow owners to update their apps"
ON apps FOR UPDATE
TO authenticated
USING (
    created_by = auth.uid()
);

-- ============================================================================
-- CATEGORIES TABLE POLICIES
-- ============================================================================

-- Allow public read of categories
CREATE POLICY "Allow public read categories"
ON categories FOR SELECT
TO anon, authenticated
USING (true);

-- Only admins can modify categories
CREATE POLICY "Allow admin modify categories"
ON categories FOR ALL
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
)
WITH CHECK (
    auth.jwt() ->> 'role' = 'admin'
);

-- ============================================================================
-- APP_INSTALLS TABLE POLICIES
-- ============================================================================

-- Users can see their own installs
CREATE POLICY "Users can view own installs"
ON app_installs FOR SELECT
TO authenticated
USING (
    user_id = auth.uid()
);

-- Users can create their own installs
CREATE POLICY "Users can create own installs"
ON app_installs FOR INSERT
TO authenticated
WITH CHECK (
    user_id = auth.uid()
);

-- Users can update their own installs
CREATE POLICY "Users can update own installs"
ON app_installs FOR UPDATE
TO authenticated
USING (
    user_id = auth.uid()
);

-- Users can delete their own installs
CREATE POLICY "Users can delete own installs"
ON app_installs FOR DELETE
TO authenticated
USING (
    user_id = auth.uid()
);

-- Admins can see all installs
CREATE POLICY "Admins can view all installs"
ON app_installs FOR SELECT
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

-- ============================================================================
-- APP_RATINGS TABLE POLICIES
-- ============================================================================

-- Public can read ratings
CREATE POLICY "Public can read ratings"
ON app_ratings FOR SELECT
TO anon, authenticated
USING (true);

-- Users can create their own ratings
CREATE POLICY "Users can create own ratings"
ON app_ratings FOR INSERT
TO authenticated
WITH CHECK (
    user_id = auth.uid()
);

-- Users can update their own ratings
CREATE POLICY "Users can update own ratings"
ON app_ratings FOR UPDATE
TO authenticated
USING (
    user_id = auth.uid()
);

-- Users can delete their own ratings
CREATE POLICY "Users can delete own ratings"
ON app_ratings FOR DELETE
TO authenticated
USING (
    user_id = auth.uid()
);

-- ============================================================================
-- APP_ANALYTICS TABLE POLICIES
-- ============================================================================

-- Only admins and app owners can view analytics
CREATE POLICY "Admins can view all analytics"
ON app_analytics FOR SELECT
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

CREATE POLICY "App owners can view their analytics"
ON app_analytics FOR SELECT
TO authenticated
USING (
    EXISTS (
        SELECT 1 FROM apps 
        WHERE apps.id = app_analytics.app_id 
        AND apps.created_by = auth.uid()
    )
);

-- Only service role can insert analytics
CREATE POLICY "Service role can insert analytics"
ON app_analytics FOR INSERT
TO service_role
WITH CHECK (true);

-- ============================================================================
-- API_KEYS TABLE POLICIES
-- ============================================================================

-- Users can view their own API keys
CREATE POLICY "Users can view own API keys"
ON api_keys FOR SELECT
TO authenticated
USING (
    user_id = auth.uid()
);

-- Users can create their own API keys
CREATE POLICY "Users can create own API keys"
ON api_keys FOR INSERT
TO authenticated
WITH CHECK (
    user_id = auth.uid()
);

-- Users can update their own API keys
CREATE POLICY "Users can update own API keys"
ON api_keys FOR UPDATE
TO authenticated
USING (
    user_id = auth.uid()
);

-- Users can revoke their own API keys
CREATE POLICY "Users can delete own API keys"
ON api_keys FOR DELETE
TO authenticated
USING (
    user_id = auth.uid()
);

-- ============================================================================
-- AUDIT_LOGS TABLE POLICIES
-- ============================================================================

-- Only admins can view audit logs
CREATE POLICY "Only admins can view audit logs"
ON audit_logs FOR SELECT
TO authenticated
USING (
    auth.jwt() ->> 'role' = 'admin'
);

-- Only service role can insert audit logs
CREATE POLICY "Service role can insert audit logs"
ON audit_logs FOR INSERT
TO service_role
WITH CHECK (true);

-- ============================================================================
-- FUNCTIONS AND TRIGGERS
-- ============================================================================

-- Function to automatically set created_by on insert
CREATE OR REPLACE FUNCTION set_created_by()
RETURNS TRIGGER AS $$
BEGIN
    NEW.created_by = auth.uid();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql SECURITY DEFINER;

-- Trigger for apps table
CREATE TRIGGER set_apps_created_by
    BEFORE INSERT ON apps
    FOR EACH ROW
    EXECUTE FUNCTION set_created_by();

-- Function to update updated_at timestamp
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply updated_at trigger to all tables
CREATE TRIGGER update_apps_updated_at
    BEFORE UPDATE ON apps
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

CREATE TRIGGER update_categories_updated_at
    BEFORE UPDATE ON categories
    FOR EACH ROW
    EXECUTE FUNCTION update_updated_at_column();

-- ============================================================================
-- INDEXES FOR PERFORMANCE
-- ============================================================================

-- Apps table indexes
CREATE INDEX IF NOT EXISTS idx_apps_status_category ON apps(status, category_id) WHERE status = 'published';
CREATE INDEX IF NOT EXISTS idx_apps_status_featured ON apps(status, is_featured, featured_order) WHERE is_featured = true;
CREATE INDEX IF NOT EXISTS idx_apps_created_by ON apps(created_by);
CREATE INDEX IF NOT EXISTS idx_apps_slug ON apps(slug);

-- Full-text search index
CREATE INDEX IF NOT EXISTS idx_apps_search ON apps 
USING gin(to_tsvector('english', name || ' ' || COALESCE(short_description, '')));

-- App installs indexes
CREATE INDEX IF NOT EXISTS idx_app_installs_user_id ON app_installs(user_id);
CREATE INDEX IF NOT EXISTS idx_app_installs_app_id ON app_installs(app_id);

-- App ratings indexes
CREATE INDEX IF NOT EXISTS idx_app_ratings_app_id ON app_ratings(app_id);
CREATE INDEX IF NOT EXISTS idx_app_ratings_user_id ON app_ratings(user_id);

-- Analytics indexes
CREATE INDEX IF NOT EXISTS idx_app_analytics_app_id_date ON app_analytics(app_id, date);

-- Audit logs indexes
CREATE INDEX IF NOT EXISTS idx_audit_logs_user_id ON audit_logs(user_id);
CREATE INDEX IF NOT EXISTS idx_audit_logs_created_at ON audit_logs(created_at);

-- ============================================================================
-- VERIFICATION QUERIES
-- ============================================================================

-- Verify RLS is enabled
SELECT 
    schemaname,
    tablename,
    rowsecurity
FROM pg_tables
WHERE tablename IN ('apps', 'categories', 'app_installs', 'app_ratings', 'app_analytics', 'api_keys', 'audit_logs')
AND schemaname = 'public';

-- List all policies
SELECT 
    schemaname,
    tablename,
    policyname,
    permissive,
    roles,
    cmd,
    qual,
    with_check
FROM pg_policies
WHERE schemaname = 'public'
ORDER BY tablename, policyname;
