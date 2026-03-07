"""
Advanced Security Headers
Implements comprehensive security headers and CSP policies
"""

from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field
import re


@dataclass
class CSPPolicy:
    """Content Security Policy configuration"""
    
    # Directives
    default_src: List[str] = field(default_factory=lambda: ["'self'"])
    script_src: List[str] = field(default_factory=lambda: ["'self'"])
    style_src: List[str] = field(default_factory=lambda: ["'self'", "'unsafe-inline'"])
    img_src: List[str] = field(default_factory=lambda: ["'self'", "data:", "https:"])
    font_src: List[str] = field(default_factory=lambda: ["'self'"])
    connect_src: List[str] = field(default_factory=lambda: ["'self'"])
    media_src: List[str] = field(default_factory=lambda: ["'self'"])
    object_src: List[str] = field(default_factory=lambda: ["'none'"])
    frame_src: List[str] = field(default_factory=lambda: ["'none'"])
    frame_ancestors: List[str] = field(default_factory=lambda: ["'none'"])
    form_action: List[str] = field(default_factory=lambda: ["'self'"])
    base_uri: List[str] = field(default_factory=lambda: ["'self'"])
    manifest_src: List[str] = field(default_factory=lambda: ["'self'"])
    worker_src: List[str] = field(default_factory=lambda: ["'self'"])
    
    # Special directives
    upgrade_insecure_requests: bool = True
    block_all_mixed_content: bool = True
    
    def build(self) -> str:
        """Build CSP header value"""
        directives = []
        
        directive_map = {
            'default-src': self.default_src,
            'script-src': self.script_src,
            'style-src': self.style_src,
            'img-src': self.img_src,
            'font-src': self.font_src,
            'connect-src': self.connect_src,
            'media-src': self.media_src,
            'object-src': self.object_src,
            'frame-src': self.frame_src,
            'frame-ancestors': self.frame_ancestors,
            'form-action': self.form_action,
            'base-uri': self.base_uri,
            'manifest-src': self.manifest_src,
            'worker-src': self.worker_src,
        }
        
        for name, values in directive_map.items():
            if values:
                directives.append(f"{name} {' '.join(values)}")
        
        if self.upgrade_insecure_requests:
            directives.append('upgrade-insecure-requests')
        
        if self.block_all_mixed_content:
            directives.append('block-all-mixed-content')
        
        return '; '.join(directives)


class SecurityHeaders:
    """Comprehensive security headers manager"""
    
    # Standard security headers
    STANDARD_HEADERS = {
        'X-Content-Type-Options': 'nosniff',
        'X-Frame-Options': 'DENY',
        'X-XSS-Protection': '1; mode=block',
        'Referrer-Policy': 'strict-origin-when-cross-origin',
        'Permissions-Policy': (
            'accelerometer=(), '
            'camera=(), '
            'geolocation=(), '
            'gyroscope=(), '
            'magnetometer=(), '
            'microphone=(), '
            'payment=(), '
            'usb=()'
        ),
        'Cross-Origin-Embedder-Policy': 'require-corp',
        'Cross-Origin-Opener-Policy': 'same-origin',
        'Cross-Origin-Resource-Policy': 'cross-origin',
    }
    
    def __init__(self, csp_policy: Optional[CSPPolicy] = None):
        self.csp_policy = csp_policy or CSPPolicy()
    
    def get_headers(self, include_csp: bool = True) -> Dict[str, str]:
        """Get all security headers"""
        headers = self.STANDARD_HEADERS.copy()
        
        if include_csp:
            headers['Content-Security-Policy'] = self.csp_policy.build()
        
        return headers
    
    def get_api_headers(self) -> Dict[str, str]:
        """Get security headers for API responses (stricter CSP)"""
        headers = self.STANDARD_HEADERS.copy()
        
        # Stricter CSP for API (no inline scripts/styles needed)
        api_csp = CSPPolicy(
            default_src=["'none'"],
            frame_ancestors=["'none'"],
            upgrade_insecure_requests=True,
            block_all_mixed_content=True,
        )
        headers['Content-Security-Policy'] = api_csp.build()
        
        return headers


class SecurityHeaderValidator:
    """Validates security headers in responses"""
    
    REQUIRED_HEADERS = [
        'X-Content-Type-Options',
        'X-Frame-Options',
        'Referrer-Policy',
    ]
    
    RECOMMENDED_HEADERS = [
        'Content-Security-Policy',
        'Permissions-Policy',
        'Strict-Transport-Security',
    ]
    
    def validate(self, headers: Dict[str, str]) -> Dict[str, Any]:
        """Validate security headers"""
        results = {
            'missing_required': [],
            'missing_recommended': [],
            'invalid_values': [],
            'score': 0,
            'max_score': 100,
        }
        
        # Check required headers
        for header in self.REQUIRED_HEADERS:
            if header not in headers:
                results['missing_required'].append(header)
        
        # Check recommended headers
        for header in self.RECOMMENDED_HEADERS:
            if header not in headers:
                results['missing_recommended'].append(header)
        
        # Validate specific header values
        self._validate_values(headers, results)
        
        # Calculate score
        required_weight = 60
        recommended_weight = 30
        value_weight = 10
        
        required_score = (len(self.REQUIRED_HEADERS) - len(results['missing_required'])) / len(self.REQUIRED_HEADERS) * required_weight
        recommended_score = (len(self.RECOMMENDED_HEADERS) - len(results['missing_recommended'])) / len(self.RECOMMENDED_HEADERS) * recommended_weight
        value_score = (1 - len(results['invalid_values']) / max(len(self.REQUIRED_HEADERS), 1)) * value_weight
        
        results['score'] = round(required_score + recommended_score + value_score)
        
        return results
    
    def _validate_values(self, headers: Dict[str, str], results: Dict[str, Any]) -> None:
        """Validate specific header values"""
        
        # X-Content-Type-Options
        xcto = headers.get('X-Content-Type-Options', '').lower()
        if xcto and xcto != 'nosniff':
            results['invalid_values'].append({
                'header': 'X-Content-Type-Options',
                'value': xcto,
                'expected': 'nosniff'
            })
        
        # X-Frame-Options
        xfo = headers.get('X-Frame-Options', '').upper()
        if xfo and xfo not in ['DENY', 'SAMEORIGIN']:
            results['invalid_values'].append({
                'header': 'X-Frame-Options',
                'value': xfo,
                'expected': 'DENY or SAMEORIGIN'
            })
        
        # Referrer-Policy
        rp = headers.get('Referrer-Policy', '').lower()
        valid_rp = [
            'no-referrer',
            'no-referrer-when-downgrade',
            'origin',
            'origin-when-cross-origin',
            'same-origin',
            'strict-origin',
            'strict-origin-when-cross-origin',
            'unsafe-url'
        ]
        if rp and rp not in valid_rp:
            results['invalid_values'].append({
                'header': 'Referrer-Policy',
                'value': rp,
                'expected': ', '.join(valid_rp)
            })


class CORSPolicy:
    """CORS policy configuration"""
    
    def __init__(
        self,
        allow_origins: List[str],
        allow_methods: Optional[List[str]] = None,
        allow_headers: Optional[List[str]] = None,
        allow_credentials: bool = False,
        max_age: int = 600,
        expose_headers: Optional[List[str]] = None,
    ):
        self.allow_origins = allow_origins
        self.allow_methods = allow_methods or ['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS', 'PATCH']
        self.allow_headers = allow_headers or [
            'Content-Type',
            'Authorization',
            'X-Requested-With',
            'X-API-Key',
            'X-Request-ID',
        ]
        self.allow_credentials = allow_credentials
        self.max_age = max_age
        self.expose_headers = expose_headers or ['X-Request-ID', 'X-RateLimit-Limit', 'X-RateLimit-Remaining']
    
    def get_headers(self, origin: Optional[str] = None) -> Dict[str, str]:
        """Get CORS headers for a request"""
        headers = {}
        
        # Check if origin is allowed
        if origin and (origin in self.allow_origins or '*' in self.allow_origins):
            headers['Access-Control-Allow-Origin'] = origin
        elif '*' in self.allow_origins:
            headers['Access-Control-Allow-Origin'] = '*'
        
        headers['Access-Control-Allow-Methods'] = ', '.join(self.allow_methods)
        headers['Access-Control-Allow-Headers'] = ', '.join(self.allow_headers)
        headers['Access-Control-Max-Age'] = str(self.max_age)
        headers['Access-Control-Expose-Headers'] = ', '.join(self.expose_headers)
        
        if self.allow_credentials:
            headers['Access-Control-Allow-Credentials'] = 'true'
        
        return headers
    
    def is_origin_allowed(self, origin: str) -> bool:
        """Check if an origin is allowed"""
        if '*' in self.allow_origins:
            return True
        if origin in self.allow_origins:
            return True
        
        # Check wildcard patterns
        for allowed in self.allow_origins:
            if allowed.startswith('*.'):
                domain = allowed[2:]
                if origin.endswith(domain) or origin == domain:
                    return True
        
        return False


# Pre-configured policies
PRODUCTION_CSP = CSPPolicy(
    default_src=["'self'"],
    script_src=["'self'", "'unsafe-inline'"],  # React needs inline scripts for hydration
    style_src=["'self'", "'unsafe-inline'"],
    img_src=["'self'", "data:", "https:", "blob:"],
    font_src=["'self'", "data:", "https:"],
    connect_src=["'self'", "https://*.sourcesage.co", "https://*.supabase.co"],
    frame_ancestors=["'none'"],
    upgrade_insecure_requests=True,
)

API_CSP = CSPPolicy(
    default_src=["'none'"],
    frame_ancestors=["'none'"],
    upgrade_insecure_requests=True,
    block_all_mixed_content=True,
)

# Global instances
security_headers = SecurityHeaders(PRODUCTION_CSP)
header_validator = SecurityHeaderValidator()
