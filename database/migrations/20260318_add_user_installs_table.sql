-- Add user_installs table for tracking app installations
-- Migration: 20260318_add_user_installs_table
-- Description: Track which users have installed which apps
-- Created: 2026-03-18

CREATE TABLE IF NOT EXISTS user_installs (
  id VARCHAR(36) PRIMARY KEY,
  user_id VARCHAR(255) NOT NULL COMMENT 'User ID (from auth)',
  app_slug VARCHAR(100) NOT NULL COMMENT 'App slug',
  installed_at TIMESTAMP(3) WITH TIME ZONE NOT NULL DEFAULT CURRENT_TIMESTAMP(3) COMMENT 'When the app was installed',

  CONSTRAINT ix_user_installs_user_app UNIQUE (user_id, app_slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Create indexes for performance
CREATE INDEX ix_user_installs_user_id ON user_installs(user_id);
CREATE INDEX ix_user_installs_app_slug ON user_installs(app_slug);
CREATE INDEX ix_user_installs_installed_at ON user_installs(installed_at);

-- Add comment to table for documentation
ALTER TABLE user_installs COMMENT = 'User app installations tracking table';
