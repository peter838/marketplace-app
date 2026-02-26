-- Marketplace Apps Database Schema - MySQL 8.0

-- Enable UUID
SET @uuid_enabled = (SELECT COUNT(*) FROM information_schema.plugins 
                     WHERE plugin_name = 'uuid_v4' AND plugin_status = 'ACTIVE');

-- App Categories
CREATE TABLE IF NOT EXISTS app_categories (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    slug VARCHAR(50) UNIQUE NOT NULL,
    name VARCHAR(100) NOT NULL,
    description TEXT,
    icon_url TEXT,
    parent_id CHAR(36),
    display_order INT DEFAULT 0,
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_id) REFERENCES app_categories(id) ON DELETE SET NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Apps (main registry)
CREATE TABLE IF NOT EXISTS apps (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    name VARCHAR(255) NOT NULL,
    slug VARCHAR(100) UNIQUE NOT NULL,
    description TEXT,
    short_description VARCHAR(255),
    developer_id CHAR(36) NOT NULL,
    primary_category_id CHAR(36),
    logo_url TEXT,
    website_url TEXT,
    status VARCHAR(20) DEFAULT 'pending',
    approval_notes TEXT,
    key_features JSON,
    screenshots JSON,
    demo_video_url TEXT,
    pricing_type VARCHAR(20) DEFAULT 'free',
    pricing_details JSON,
    support_email VARCHAR(255),
    documentation_url TEXT,
    average_rating DECIMAL(2,1) DEFAULT 0,
    review_count INT DEFAULT 0,
    install_count INT DEFAULT 0,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (primary_category_id) REFERENCES app_categories(id),
    INDEX idx_apps_status (status),
    INDEX idx_apps_slug (slug),
    FULLTEXT INDEX idx_apps_search (name, description, short_description)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- App to Category mapping
CREATE TABLE IF NOT EXISTS app_category_mappings (
    app_id CHAR(36) NOT NULL,
    category_id CHAR(36) NOT NULL,
    is_primary BOOLEAN DEFAULT FALSE,
    PRIMARY KEY (app_id, category_id),
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    FOREIGN KEY (category_id) REFERENCES app_categories(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- App Tags
CREATE TABLE IF NOT EXISTS app_tags (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    name VARCHAR(50) UNIQUE NOT NULL,
    color VARCHAR(7) DEFAULT '#3B82F6',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- App to Tag mapping
CREATE TABLE IF NOT EXISTS app_tag_mappings (
    app_id CHAR(36) NOT NULL,
    tag_id CHAR(36) NOT NULL,
    PRIMARY KEY (app_id, tag_id),
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    FOREIGN KEY (tag_id) REFERENCES app_tags(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- App Versions
CREATE TABLE IF NOT EXISTS app_versions (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    app_id CHAR(36) NOT NULL,
    version VARCHAR(50) NOT NULL,
    manifest JSON NOT NULL,
    changelog TEXT,
    status VARCHAR(20) DEFAULT 'pending',
    reviewed_by CHAR(36),
    reviewed_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    INDEX idx_app_versions_app (app_id, version)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Capabilities
CREATE TABLE IF NOT EXISTS capabilities (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    app_id CHAR(36) NOT NULL,
    type VARCHAR(50) NOT NULL,
    config JSON DEFAULT '{}',
    is_active BOOLEAN DEFAULT FALSE,
    approved_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id) ON DELETE CASCADE,
    INDEX idx_capabilities_app (app_id),
    INDEX idx_capabilities_type (type)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- API Credentials
CREATE TABLE IF NOT EXISTS api_credentials (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    capability_id CHAR(36) NOT NULL,
    client_id VARCHAR(255) UNIQUE NOT NULL,
    client_secret_hash VARCHAR(255) NOT NULL,
    scopes JSON DEFAULT '[]',
    rate_limit_per_minute INT DEFAULT 60,
    last_used_at TIMESTAMP NULL,
    expires_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (capability_id) REFERENCES capabilities(id) ON DELETE CASCADE,
    INDEX idx_api_credentials_client (client_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Webhooks
CREATE TABLE IF NOT EXISTS webhooks (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    capability_id CHAR(36) NOT NULL,
    url TEXT NOT NULL,
    events JSON NOT NULL,
    secret VARCHAR(255),
    is_active BOOLEAN DEFAULT TRUE,
    failed_count INT DEFAULT 0,
    last_triggered_at TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (capability_id) REFERENCES capabilities(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- OAuth2 Configs
CREATE TABLE IF NOT EXISTS oauth2_configs (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    capability_id CHAR(36) NOT NULL,
    redirect_uris JSON NOT NULL,
    allowed_scopes JSON DEFAULT '["openid", "profile", "email"]',
    consent_screen JSON,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (capability_id) REFERENCES capabilities(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Product Push Configs
CREATE TABLE IF NOT EXISTS product_push_configs (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    capability_id CHAR(36) NOT NULL,
    marketplace_id INT NOT NULL,
    sync_mode VARCHAR(20) DEFAULT 'manual',
    field_mapping JSON,
    last_sync_at TIMESTAMP NULL,
    sync_stats JSON DEFAULT '{"total": 0, "success": 0, "failed": 0}',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (capability_id) REFERENCES capabilities(id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Marketplace App Installs
CREATE TABLE IF NOT EXISTS marketplace_app_installs (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    marketplace_id INT NOT NULL,
    app_id CHAR(36) NOT NULL,
    installed_by CHAR(36),
    config JSON DEFAULT '{}',
    is_active BOOLEAN DEFAULT TRUE,
    installed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    uninstalled_at TIMESTAMP NULL,
    FOREIGN KEY (app_id) REFERENCES apps(id),
    INDEX idx_installs_marketplace (marketplace_id),
    INDEX idx_installs_app (app_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Audit Logs
CREATE TABLE IF NOT EXISTS app_audit_logs (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    app_id CHAR(36),
    capability_id CHAR(36),
    action VARCHAR(100) NOT NULL,
    payload JSON,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id),
    FOREIGN KEY (capability_id) REFERENCES capabilities(id),
    INDEX idx_audit_logs_app (app_id),
    INDEX idx_audit_logs_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Featured Apps
CREATE TABLE IF NOT EXISTS featured_apps (
    id CHAR(36) PRIMARY KEY DEFAULT (UUID()),
    app_id CHAR(36) NOT NULL,
    section VARCHAR(50) NOT NULL,
    display_order INT DEFAULT 0,
    start_date TIMESTAMP NULL,
    end_date TIMESTAMP NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (app_id) REFERENCES apps(id),
    INDEX idx_featured_section (section, display_order)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;
