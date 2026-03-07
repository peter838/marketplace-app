"""Core modules for the App Marketplace platform."""

from app.core.config import settings, get_settings
from app.core.security import (
    RequestSigner,
    CSRFProtection,
    sanitize_html,
    sanitize_search_query,
    validate_slug,
    generate_secure_id,
    request_signer,
    csrf_protection,
)
from app.core.cache import (
    MemoryCacheBackend,
    cache_key_apps,
    cache_key_app,
    cache_key_categories,
    cache_key_analytics,
    get_cache,
)
from app.core.logging import (
    setup_logging,
    get_logger,
    RequestLogger,
)
from app.core.rate_limiter import (
    RateLimiter,
    RateLimitResult,
    get_rate_limiter,
    rate_limit,
)
from app.core.validation import (
    validate_email,
    validate_url,
    validate_username,
    sanitize_html,
    sanitize_search_query,
    validate_slug,
    sanitize_filename,
)
from app.core.structured_logging import (
    StructuredLogger,
    get_correlation_id,
    set_correlation_id,
    clear_context,
    LogContext,
)
from app.core.jwt_refresh import (
    JWTRefreshManager,
    TokenPair,
    RefreshTokenData,
    jwt_refresh_manager,
)
from app.core.file_validation import (
    FileValidationError,
    FileValidationResult,
    validate_app_icon,
    validate_screenshot,
    sanitize_filename,
)
from app.core.feature_flags import (
    FeatureFlag,
    FeatureFlagManager,
    feature_flag_manager,
    feature_required,
)
from app.core.api_responses import (
    ErrorCode,
    APIError,
    APIResponse,
    APIException,
    ValidationException,
    NotFoundException,
    UnauthorizedException,
    ForbiddenException,
    RateLimitException,
    FileUploadException,
    success_response,
    error_response,
    paginated_response,
)

# New modules
from app.core.api_versioning import (
    APIVersion,
    APIVersionManager,
    VersionStatus,
    VersionedAPIRoute,
    version_manager,
    get_api_version,
)
from app.core.background_jobs import (
    Job,
    JobStatus,
    JobPriority,
    JobResult,
    JobHandler,
    BackgroundJobQueue,
    job_queue,
)
from app.core.data_export import (
    ExportFormat,
    ExportConfig,
    ExportResult,
    DataExporter,
    AppDataExporter,
    data_exporter,
    app_data_exporter,
)
from app.core.audit_logger import (
    AuditEventType,
    AuditSeverity,
    AuditEvent,
    AuditLogger,
    audit_logger,
)
from app.core.connection_monitor import (
    PoolHealthStatus,
    PoolMetrics,
    ConnectionPoolMonitor,
    pool_monitor,
)
from app.core.seed_data import (
    DataSeeder,
    seeder,
)

__all__ = [
    # Config
    "settings",
    "get_settings",
    
    # Security
    "RequestSigner",
    "CSRFProtection",
    "sanitize_html",
    "sanitize_search_query",
    "validate_slug",
    "generate_secure_id",
    "request_signer",
    "csrf_protection",
    
    # Cache
    "MemoryCacheBackend",
    "cache_key_apps",
    "cache_key_app",
    "cache_key_categories",
    "cache_key_analytics",
    "get_cache",
    
    # Logging
    "setup_logging",
    "get_logger",
    "RequestLogger",
    
    # Rate Limiting
    "RateLimiter",
    "RateLimitResult",
    "get_rate_limiter",
    "rate_limit",
    
    # Validation
    "validate_email",
    "validate_url",
    "validate_username",
    
    # Structured Logging
    "StructuredLogger",
    "get_correlation_id",
    "set_correlation_id",
    "clear_context",
    "LogContext",
    
    # JWT Refresh
    "JWTRefreshManager",
    "TokenPair",
    "RefreshTokenData",
    "jwt_refresh_manager",
    
    # File Validation
    "FileValidator",
    "FileValidationResult",
    "validate_app_icon",
    "validate_screenshot",
    "sanitize_filename",
    
    # Feature Flags
    "FeatureFlag",
    "FeatureFlagManager",
    "feature_flag_manager",
    "feature_required",
    
    # API Responses
    "ErrorCode",
    "APIError",
    "APIResponse",
    "APIException",
    "ValidationException",
    "NotFoundException",
    "UnauthorizedException",
    "ForbiddenException",
    "RateLimitException",
    "FileUploadException",
    "success_response",
    "error_response",
    "paginated_response",
    
    # API Versioning
    "APIVersion",
    "APIVersionManager",
    "VersionStatus",
    "VersionedAPIRoute",
    "version_manager",
    "get_api_version",
    
    # Background Jobs
    "Job",
    "JobStatus",
    "JobPriority",
    "JobResult",
    "JobHandler",
    "BackgroundJobQueue",
    "job_queue",
    
    # Data Export
    "ExportFormat",
    "ExportConfig",
    "ExportResult",
    "DataExporter",
    "AppDataExporter",
    "data_exporter",
    "app_data_exporter",
    
    # Audit Logger
    "AuditEventType",
    "AuditSeverity",
    "AuditEvent",
    "AuditLogger",
    "audit_logger",
    
    # Connection Monitor
    "PoolHealthStatus",
    "PoolMetrics",
    "ConnectionPoolMonitor",
    "pool_monitor",
    
    # Seed Data
    "DataSeeder",
    "seeder",
]
