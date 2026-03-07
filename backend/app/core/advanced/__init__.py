"""
Advanced features for App Marketplace
"""

from .edge_caching import edge_cache_manager, EdgeCacheManager, CacheTags, cached_response
from .request_optimization import (
    request_coalescer,
    connection_pool_optimizer,
    response_compressor,
    RequestCoalescer,
    ConnectionPoolOptimizer,
    RequestBatcher,
    ResponseCompressor,
)
from .security_headers import (
    security_headers,
    header_validator,
    SecurityHeaders,
    CSPPolicy,
    CORSPolicy,
    PRODUCTION_CSP,
    API_CSP,
)
from .search_autocomplete import search_autocomplete, SearchAutocomplete, AutocompleteResult, SearchSuggestion
from .app_ratings import rating_manager, RatingManager, ReviewStatus, ReviewSort
from .bulk_operations import bulk_operation_manager, BulkOperationManager, BulkOperationType, BulkOperationStatus
from .webhook_delivery import webhook_delivery_system, WebhookDeliverySystem, WebhookEndpoint, DeliveryAttempt, WebhookDelivery
from .bot_detection import bot_detector, BotDetector, BotDetectionResult
from .image_optimizer import image_optimizer, ImageOptimizer, ImageFormat, ImageSize, OptimizationResult, ResponsiveImageSet
from .cache_invalidation import cache_invalidator, CacheInvalidator, CacheInvalidation, CacheTag, InvalidationPattern, InvalidationPriority
from .circuit_breaker import circuit_breaker_registry, CircuitBreaker, CircuitState
from .api_key_versioning import api_key_version_manager, APIKeyVersionManager
from .device_fingerprint import fingerprint_manager, FingerprintManager, DeviceFingerprint, FingerprintComparison, FingerprintRiskLevel
from .sql_injection_detector import sqli_detector, SQLInjectionDetector

__all__ = [
    # Edge Caching
    'edge_cache_manager',
    'EdgeCacheManager',
    'CacheTags',
    'cached_response',
    
    # Request Optimization
    'request_coalescer',
    'connection_pool_optimizer',
    'response_compressor',
    'RequestCoalescer',
    'ConnectionPoolOptimizer',
    'RequestBatcher',
    'ResponseCompressor',
    
    # Security Headers
    'security_headers',
    'header_validator',
    'SecurityHeaders',
    'CSPPolicy',
    'CORSPolicy',
    'PRODUCTION_CSP',
    'API_CSP',
    
    # Search Autocomplete
    'search_autocomplete',
    'SearchAutocomplete',
    'AutocompleteResult',
    'SearchSuggestion',
    
    # App Ratings
    'rating_manager',
    'RatingManager',
    'ReviewStatus',
    'ReviewSort',
    
    # Bulk Operations
    'bulk_operation_manager',
    'BulkOperationManager',
    'BulkOperationType',
    'BulkOperationStatus',
    
    # Webhook Delivery
    'webhook_delivery_system',
    'WebhookDeliverySystem',
    'WebhookEndpoint',
    'DeliveryAttempt',
    'WebhookDelivery',
    
    # Bot Detection
    'bot_detector',
    'BotDetector',
    'BotDetectionResult',
    
    # Image Optimizer
    'image_optimizer',
    'ImageOptimizer',
    'ImageFormat',
    'ImageSize',
    'OptimizationResult',
    'ResponsiveImageSet',
    
    # Cache Invalidation
    'cache_invalidator',
    'CacheInvalidator',
    'CacheInvalidation',
    'CacheTag',
    'InvalidationPattern',
    'InvalidationPriority',
    
    # Circuit Breaker
    'circuit_breaker_registry',
    'CircuitBreaker',
    'CircuitState',
    
    # API Key Versioning
    'api_key_version_manager',
    'APIKeyVersionManager',
    
    # Device Fingerprint
    'fingerprint_manager',
    'FingerprintManager',
    'DeviceFingerprint',
    'FingerprintComparison',
    'FingerprintRiskLevel',
    
    # SQL Injection Detector
    'sqli_detector',
    'SQLInjectionDetector',
]
