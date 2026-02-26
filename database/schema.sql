-- Marketplace Apps Database Schema
-- PostgreSQL 15+

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- App Categories
CREATE TABLE app_categories (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    slug VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    icon_url TEXT,
    parent_id UUID REFERENCES app_categories(id),
    display_order INT DEFAULT 0,
    is_active BOOLEAN DEFAULT true,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Apps (main registry)
CREATE TABLE apps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    short_description VARCHAR(255),
    developer_id UUID NOT NULL, -- references users table
    primary_category_id UUID REFERENCES app_categories(id),
    logo_url TEXT,
    website_url TEXT,
    status VARCHAR(20) DEFAULT 'pending', -- pending, approved, rejected, suspended
    approval_notes TEXT,
    key_features JSONB DEFAULT '[]',
    screenshots JSONB DEFAULT '[]',
    demo_video_url TEXT,
    pricing_type VARCHAR(20) DEFAULT 'free', -- free, freemium, paid
    pricing_details JSONB,
    support_email VARCHAR(255),
    documentation_url TEXT,
    average_rating DECIMAL(2,1) DEFAULT 0,
    review_count INT DEFAULT 0,
    install_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW()
);

-- App to Category mapping
CREATE TABLE app_category_mappings (
    app_id UUID REFERENCES apps(id) ON DELETE CASCADE,
    category_id UUID REFERENCES app_categories(id) ON DELETE CASCADE,
    is_primary BOOLEAN DEFAULT false,
    PRIMARY KEY (app_id, category_id)
);

-- App Tags
CREATE TABLE app_tags (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name VARCHAR(50) UNIQUE NOT NULL,
    color VARCHAR(7) DEFAULT '#3B82F6',
    created_at TIMESTAMP DEFAULT NOW()
);

-- App to Tag mapping
CREATE TABLE app_tag_mappings (
    app_id UUID REFERENCES apps(id) ON DELETE CASCADE,
    tag_id UUID REFERENCES app_tags(id) ON DELETE CASCADE,
    PRIMARY KEY (app_id, tag_id)
);

-- App Versions
CREATE TABLE app_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID REFERENCES apps(id) ON DELETE CASCADE,
    version VARCHAR(50) NOT NULL,
    manifest JSONB NOT NULL,
    changelog TEXT,
    status VARCHAR(20) DEFAULT 'pending',
    reviewed_by UUID,
    reviewed_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Capabilities
CREATE TABLE capabilities (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID REFERENCES apps(id) ON DELETE CASCADE,
    type VARCHAR(50) NOT NULL, -- api_access, webhook, oauth2, product_push
    config JSONB NOT NULL DEFAULT '{}',
    is_active BOOLEAN DEFAULT false,
    approved_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- API Credentials
CREATE TABLE api_credentials (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    capability_id UUID REFERENCES capabilities(id) ON DELETE CASCADE,
    client_id VARCHAR(255) UNIQUE NOT NULL,
    client_secret_hash VARCHAR(255) NOT NULL,
    scopes JSONB DEFAULT '[]',
    rate_limit_per_minute INT DEFAULT 60,
    last_used_at TIMESTAMP,
    expires_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Webhooks
CREATE TABLE webhooks (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    capability_id UUID REFERENCES capabilities(id) ON DELETE CASCADE,
    url TEXT NOT NULL,
    events JSONB NOT NULL,
    secret VARCHAR(255),
    is_active BOOLEAN DEFAULT true,
    failed_count INT DEFAULT 0,
    last_triggered_at TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- OAuth2 Configs
CREATE TABLE oauth2_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    capability_id UUID REFERENCES capabilities(id) ON DELETE CASCADE,
    redirect_uris JSONB NOT NULL,
    allowed_scopes JSONB DEFAULT '["openid", "profile", "email"]',
    consent_screen JSONB,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Product Push Configs
CREATE TABLE product_push_configs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    capability_id UUID REFERENCES capabilities(id) ON DELETE CASCADE,
    marketplace_id INT NOT NULL,
    sync_mode VARCHAR(20) DEFAULT 'manual', -- manual, auto, scheduled
    field_mapping JSONB,
    last_sync_at TIMESTAMP,
    sync_stats JSONB DEFAULT '{"total": 0, "success": 0, "failed": 0}',
    created_at TIMESTAMP DEFAULT NOW()
);

-- Marketplace App Installs
CREATE TABLE marketplace_app_installs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    marketplace_id INT NOT NULL,
    app_id UUID REFERENCES apps(id),
    installed_by UUID,
    config JSONB DEFAULT '{}',
    is_active BOOLEAN DEFAULT true,
    installed_at TIMESTAMP DEFAULT NOW(),
    uninstalled_at TIMESTAMP
);

-- Audit Logs
CREATE TABLE app_audit_logs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID REFERENCES apps(id),
    capability_id UUID REFERENCES capabilities(id),
    action VARCHAR(100) NOT NULL,
    payload JSONB,
    ip_address INET,
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Featured Apps
CREATE TABLE featured_apps (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    app_id UUID REFERENCES apps(id),
    section VARCHAR(50) NOT NULL, -- hero, trending, new_arrivals
    display_order INT DEFAULT 0,
    start_date TIMESTAMP,
    end_date TIMESTAMP,
    created_at TIMESTAMP DEFAULT NOW()
);

-- Full-text search index
CREATE INDEX idx_apps_search ON apps USING gin(to_tsvector('english', 
    coalesce(name, '') || ' ' || 
    coalesce(description, '') || ' ' || 
    coalesce(short_description, '')
));

-- Insert default categories
INSERT INTO app_categories (slug, name, description, display_order) VALUES
('sourcing-procurement', 'Sourcing & Procurement', 'Tools for finding suppliers, managing RFQs, and automating procurement', 1),
('product-management', 'Product Management', 'PIM, bulk uploads, inventory sync, and catalog management', 2),
('pricing-margins', 'Pricing & Margins', 'Dynamic pricing, cost analysis, and margin optimization', 3),
('logistics-fulfillment', 'Logistics & Fulfillment', 'Shipping, warehousing, order tracking, and 3PL integrations', 4),
('payments-finance', 'Payments & Finance', 'Payment processing, invoicing, and financial reporting', 5),
('analytics-reporting', 'Analytics & Reporting', 'Sales analytics, dashboards, and business intelligence', 6),
('communication', 'Communication', 'Supplier messaging, notifications, and collaboration tools', 7),
('compliance-security', 'Compliance & Security', 'Tax, regulatory compliance, and data security tools', 8),
('productivity-workflow', 'Productivity & Workflow', 'Approvals, automation, and productivity enhancements', 9),
('integration-connectivity', 'Integration & Connectivity', 'ERP, accounting, CRM, and custom integrations', 10);
