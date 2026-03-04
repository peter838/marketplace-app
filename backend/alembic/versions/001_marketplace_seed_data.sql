-- Seed data for marketplace MVP
-- Run this in Supabase SQL Editor

-- Insert categories if not exist
INSERT INTO app_categories (slug, name, description, display_order, is_active) VALUES
('sourcing-procurement', 'Sourcing & Procurement', 'Tools for finding suppliers, managing RFQs, and automating procurement', 1, true),
('analytics-reporting', 'Analytics & Reporting', 'Sales analytics, dashboards, and business intelligence', 2, true),
('payments-finance', 'Payments & Finance', 'Payment processing, invoicing, and financial reporting', 3, true)
ON CONFLICT (slug) DO NOTHING;

-- Insert apps (using the existing schema from database/schema.sql)
-- Note: These will be linked to the existing apps table structure

-- First, let's check if we need to add sample apps
-- The existing schema uses UUIDs, so we'll insert with proper UUID generation

-- Insert Kumpulan app
INSERT INTO apps (
    id, name, slug, description, short_description, developer_id,
    primary_category_id, logo_url, website_url, status,
    key_features, screenshots, pricing_type, pricing_details,
    support_email, documentation_url, average_rating, review_count, install_count
) VALUES (
    gen_random_uuid(),
    'Kumpulan',
    'kumpulan',
    'Kumpulan enables group buying and consolidated purchasing across multiple buyers. Save costs by pooling orders together and negotiating better rates with suppliers.\n\nFeatures:\n- Create and manage buying groups\n- Invite team members and external buyers\n- Consolidate orders automatically\n- Track savings and group performance',
    'Group buying made simple for procurement teams',
    '00000000-0000-0000-0000-000000000001', -- placeholder developer_id
    (SELECT id FROM app_categories WHERE slug = 'sourcing-procurement'),
    'https://placehold.co/128x128/2563eb/ffffff?text=K',
    'https://kumpulan.sourcesage.co',
    'approved',
    '["Group buying", "Order consolidation", "Savings tracking", "Team collaboration"]',
    '["https://placehold.co/800x450/2563eb/ffffff?text=Dashboard", "https://placehold.co/800x450/2563eb/ffffff?text=Groups", "https://placehold.co/800x450/2563eb/ffffff?text=Orders"]',
    'freemium',
    '{"free_tier": "Up to 5 group members", "paid_tier": "Unlimited members, advanced analytics"}',
    'support@sourcesage.co',
    'https://docs.sourcesage.co/kumpulan',
    4.5,
    125,
    1250
) ON CONFLICT (slug) DO NOTHING;

-- Insert ProcureAnalytics app
INSERT INTO apps (
    id, name, slug, description, short_description, developer_id,
    primary_category_id, logo_url, website_url, status,
    key_features, screenshots, pricing_type, pricing_details,
    support_email, documentation_url, average_rating, review_count, install_count
) VALUES (
    gen_random_uuid(),
    'ProcureAnalytics',
    'procure-analytics',
    'Get deep insights into your procurement data with ProcureAnalytics. Visualize spending patterns, identify cost-saving opportunities, and make data-driven decisions.\n\nFeatures:\n- Interactive dashboards\n- Spend analysis and categorization\n- Supplier performance metrics\n- Custom report builder',
    'Advanced analytics for procurement decisions',
    '00000000-0000-0000-0000-000000000001',
    (SELECT id FROM app_categories WHERE slug = 'analytics-reporting'),
    'https://placehold.co/128x128/059669/ffffff?text=PA',
    'https://analytics.sourcesage.co',
    'approved',
    '["Interactive dashboards", "Spend analysis", "Supplier metrics", "Custom reports"]',
    '["https://placehold.co/800x450/059669/ffffff?text=Analytics", "https://placehold.co/800x450/059669/ffffff?text=Reports"]',
    'paid',
    '{"starter": "$49/month", "professional": "$149/month", "enterprise": "Contact us"}',
    'support@sourcesage.co',
    'https://docs.sourcesage.co/analytics',
    4.2,
    89,
    890
) ON CONFLICT (slug) DO NOTHING;

-- Insert InvoiceSync app
INSERT INTO apps (
    id, name, slug, description, short_description, developer_id,
    primary_category_id, logo_url, website_url, status,
    key_features, screenshots, pricing_type, pricing_details,
    support_email, documentation_url, average_rating, review_count, install_count
) VALUES (
    gen_random_uuid(),
    'InvoiceSync',
    'invoice-sync',
    'Streamline your invoice workflow with InvoiceSync. Automatically match invoices to POs, detect discrepancies, and accelerate payment processing.\n\nFeatures:\n- OCR invoice extraction\n- Automatic PO matching\n- Exception handling\n- ERP integration',
    'Automated invoice processing and reconciliation',
    '00000000-0000-0000-0000-000000000001',
    (SELECT id FROM app_categories WHERE slug = 'payments-finance'),
    'https://placehold.co/128x128/d97706/ffffff?text=IS',
    'https://invoicesync.sourcesage.co',
    'approved',
    '["OCR extraction", "PO matching", "Exception handling", "ERP integration"]',
    '["https://placehold.co/800x450/d97706/ffffff?text=Invoices", "https://placehold.co/800x450/d97706/ffffff?text=Matching"]',
    'freemium',
    '{"free_tier": "50 invoices/month", "paid_tier": "Unlimited invoices, multi-ERP support"}',
    'support@sourcesage.co',
    'https://docs.sourcesage.co/invoicesync',
    4.7,
    210,
    2100
) ON CONFLICT (slug) DO NOTHING;
