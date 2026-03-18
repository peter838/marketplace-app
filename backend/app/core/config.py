"""Application configuration."""
from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # Database
    database_url: str = Field(
        default="sqlite+aiosqlite:///:memory:",
        description="Database connection URL",
    )

    # Redis (for rate limiting)
    redis_url: str = Field(
        default="redis://localhost:6379/0",
        description="Redis connection URL",
    )

    # Security
    secret_key: str = Field(
        default="dev-secret-key-change-in-production",
        description="Secret key for JWT/signing",
    )
    algorithm: str = Field(default="HS256", description="JWT algorithm")
    access_token_expire_minutes: int = Field(default=30, description="Access token expiry")

    # AWS
    aws_region: str = Field(default="ap-southeast-1", description="AWS region")

    # Rate Limiting
    rate_limit_storage_url: str = Field(
        default="redis://localhost:6379/0",
        description="Rate limit storage URL",
    )
    rate_limit_default: str = Field(
        default="100/minute",
        description="Default rate limit",
    )

    # Analytics
    enable_analytics: bool = Field(default=False, description="Enable analytics")

    # Application
    app_name: str = Field(default="Marketplace APP", description="Application name")
    debug: bool = Field(default=True, description="Debug mode")

    # Frontend
    frontend_url: str = Field(
        default="http://localhost:5173",
        description="Frontend URL",
    )


@lru_cache()
def get_settings() -> Settings:
    """Get cached settings instance."""
    return Settings()


# Global settings instance
settings = get_settings()
