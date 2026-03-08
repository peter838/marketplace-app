"""
Web Application Firewall (WAF) - Advanced Threat Protection
Blocks malicious traffic before it reaches the application
"""
import re
import hashlib
import ipaddress
from typing import Optional, List, Dict, Set, Callable
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
import asyncio
from collections import defaultdict

from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

from app.core.logging import get_logger

logger = get_logger(__name__)


class ThreatLevel(Enum):
    """Threat severity levels"""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class BlockReason(Enum):
    """Reasons for blocking a request"""
    SQL_INJECTION = "sql_injection"
    XSS = "xss"
    PATH_TRAVERSAL = "path_traversal"
    COMMAND_INJECTION = "command_injection"
    BOT_DETECTED = "bot_detected"
    RATE_LIMIT = "rate_limit"
    GEO_BLOCKED = "geo_blocked"
    IP_REPUTATION = "ip_reputation"
    ANOMALY_DETECTED = "anomaly_detected"


@dataclass
class SecurityRule:
    """WAF security rule definition"""
    name: str
    pattern: re.Pattern
    threat_level: ThreatLevel
    block_reason: BlockReason
    description: str
    enabled: bool = True


@dataclass
class RequestFingerprint:
    """Fingerprint of a request for anomaly detection"""
    ip: str
    user_agent: str
    path: str
    method: str
    headers_hash: str
    timestamp: datetime = field(default_factory=datetime.utcnow)


class WAFEngine:
    """
    Web Application Firewall Engine
    
    Provides multi-layer protection against common web attacks:
    - SQL Injection detection
    - XSS payload detection
    - Path traversal prevention
    - Command injection detection
    - Bot behavior analysis
    - Rate anomaly detection
    """
    
    # SQL Injection patterns (more specific to avoid false positives)
    SQLI_PATTERNS = [
        r"(\%27)|('\s*or\s*')|('\s*and\s*')",  # Quote with OR/AND
        r"(\%3D|=)\s*[^\n]*((\%27)|(\')|(\-\-)|(\%3B)|(;))",  # Equals with SQL chars
        r"\w+\s+((\%6F)|o|(\%4F))((\%72)|r|(\%52))\s+'",  # OR with quotes
        r"union\s+select",  # UNION SELECT (case insensitive via flag)
        r"union\s+all\s+select",
        r"insert\s+into\s+\w+",  # INSERT INTO
        r"delete\s+from\s+\w+",  # DELETE FROM
        r"drop\s+table\s+\w+",  # DROP TABLE
        r"alter\s+table\s+\w+",  # ALTER TABLE
        r";\s*shutdown\s",  # Shutdown command
        r";\s*drop\s+\w+",  # Drop command
        r"benchmark\s*\(\s*\d+",  # Benchmark attacks
        r"sleep\s*\(\s*\d+",  # Time-based attacks
        r"waitfor\s+delay\s+'",  # MSSQL time delay
        r"pg_sleep\s*\(",  # PostgreSQL time delay
        r"exec\s*\(\s*sp_executesql",  # MSSQL exec
        r"cast\s*\(\s*.*\s+as\s+",  # Cast attacks
        r"convert\s*\(\s*.*\s*,\s*",  # Convert attacks
    ]
    
    # XSS patterns
    XSS_PATTERNS = [
        r"<script[^\u003e]*\u003e[\s\S]*?\u003c\s*/\s*script\s*\u003e",  # Script tags
        r"javascript\s*:",  # JavaScript protocol
        r"on\w+\s*=\s*['\"][^'\"]*['\"]",  # Event handlers
        r"<iframe[^\u003e]*\u003e",  # Iframes
        r"<object[^\u003e]*\u003e",  # Objects
        r"<embed[^\u003e]*\u003e",  # Embeds
        r"expression\s*\(",  # CSS expressions
        r"url\s*\(\s*['\"]?\s*javascript\s*:",  # JavaScript in URL
        r"data\s*:\s*text\s*/\s*html",  # Data URIs
        r"alert\s*\(\s*['\"]",  # Alert calls
        r"document\.cookie",  # Cookie access
        r"document\.location",  # Location access
        r"window\.location\s*=",  # Window location
        r"eval\s*\(",  # Eval calls
        r"String\.fromCharCode",  # Obfuscation
    ]
    
    # Path traversal patterns
    PATH_TRAVERSAL_PATTERNS = [
        r"\.\./",  # Unix traversal
        r"\.\.\\",  # Windows traversal
        r"%2e%2e%2f",  # URL encoded ../
        r"%252e%252e%252f",  # Double URL encoded
        r"\.\.//",  # Double slash
        r"etc/passwd",  # Unix password file
        r"etc/shadow",  # Unix shadow file
        r"boot\.ini",  # Windows boot
        r"win\.ini",  # Windows ini
        r"windows/system32",  # Windows system
        r"%00",  # Null byte
        r"\x00",  # Null byte
    ]
    
    # Command injection patterns
    CMD_INJECTION_PATTERNS = [
        r";\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp|chmod|chown)\s",  # Command chaining
        r"\|\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s",  # Pipe to command
        r"`\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s*[^`]*`",  # Backtick execution
        r"\$\(\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s*\)",  # Command substitution
        r"&&\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s",  # AND chaining
        r"\|\|\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s",  # OR chaining
        r"\n\s*(cat|ls|pwd|whoami|id|uname|echo|rm|mv|cp)\s",  # Newline command
        r"<\s*/\s*etc\s*/\s*passwd",  # Input redirection
        r"wget\s+http",  # Wget command
        r"curl\s+http",  # Curl command
        r"nc\s+-[el]",  # Netcat
        r"bash\s+-[ic]",  # Bash execution
        r"python\s+-[c]",  # Python execution
        r"perl\s+-[e]",  # Perl execution
    ]
    
    def __init__(self):
        self.rules: List[SecurityRule] = []
        self.blocked_ips: Set[str] = set()
        self.suspicious_ips: Dict[str, List[datetime]] = defaultdict(list)
        self.request_history: List[RequestFingerprint] = []
        self._compile_rules()
        
    def _compile_rules(self):
        """Compile all security rules"""
        # SQL Injection rules
        for i, pattern in enumerate(self.SQLI_PATTERNS):
            self.rules.append(SecurityRule(
                name=f"sqli_{i}",
                pattern=re.compile(pattern, re.IGNORECASE),
                threat_level=ThreatLevel.HIGH,
                block_reason=BlockReason.SQL_INJECTION,
                description=f"SQL Injection pattern {i}"
            ))
        
        # XSS rules
        for i, pattern in enumerate(self.XSS_PATTERNS):
            self.rules.append(SecurityRule(
                name=f"xss_{i}",
                pattern=re.compile(pattern, re.IGNORECASE),
                threat_level=ThreatLevel.HIGH,
                block_reason=BlockReason.XSS,
                description=f"XSS pattern {i}"
            ))
        
        # Path traversal rules
        for i, pattern in enumerate(self.PATH_TRAVERSAL_PATTERNS):
            self.rules.append(SecurityRule(
                name=f"path_{i}",
                pattern=re.compile(pattern, re.IGNORECASE),
                threat_level=ThreatLevel.MEDIUM,
                block_reason=BlockReason.PATH_TRAVERSAL,
                description=f"Path traversal pattern {i}"
            ))
        
        # Command injection rules
        for i, pattern in enumerate(self.CMD_INJECTION_PATTERNS):
            self.rules.append(SecurityRule(
                name=f"cmd_{i}",
                pattern=re.compile(pattern, re.IGNORECASE),
                threat_level=ThreatLevel.CRITICAL,
                block_reason=BlockReason.COMMAND_INJECTION,
                description=f"Command injection pattern {i}"
            ))
    
    def analyze_request(self, request: Request) -> Optional[Dict]:
        """
        Analyze a request for security threats
        
        Returns:
            Dict with threat details if blocked, None if safe
        """
        client_ip = self._get_client_ip(request)
        
        # Check if IP is already blocked
        if client_ip in self.blocked_ips:
            return {
                "blocked": True,
                "reason": BlockReason.IP_REPUTATION.value,
                "threat_level": ThreatLevel.HIGH.value,
                "details": "IP is in blocklist"
            }
        
        # Build request content to analyze
        content_to_check = self._extract_request_content(request)
        
        # Check all enabled rules
        for rule in self.rules:
            if not rule.enabled:
                continue
                
            if rule.pattern.search(content_to_check):
                self._record_threat(client_ip, rule)
                
                # Auto-block critical threats
                if rule.threat_level == ThreatLevel.CRITICAL:
                    self.blocked_ips.add(client_ip)
                
                return {
                    "blocked": True,
                    "reason": rule.block_reason.value,
                    "threat_level": rule.threat_level.value,
                    "rule": rule.name,
                    "details": rule.description
                }
        
        # Check for anomaly patterns
        anomaly = self._detect_anomaly(request, client_ip)
        if anomaly:
            return anomaly
        
        # Record fingerprint for future analysis
        self._record_fingerprint(request, client_ip)
        
        return None
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
    
    def _extract_request_content(self, request: Request) -> str:
        """Extract all request content for analysis"""
        content_parts = []
        
        # URL path and query
        content_parts.append(str(request.url))
        
        # Headers (selective)
        sensitive_headers = ["user-agent", "referer", "cookie"]
        for header in sensitive_headers:
            value = request.headers.get(header)
            if value:
                content_parts.append(value)
        
        # Query parameters
        for key, value in request.query_params.items():
            content_parts.append(f"{key}={value}")
        
        return " ".join(content_parts)
    
    def _record_threat(self, ip: str, rule: SecurityRule):
        """Record a detected threat"""
        self.suspicious_ips[ip].append(datetime.utcnow())
        
        # Clean old entries (older than 1 hour)
        cutoff = datetime.utcnow() - timedelta(hours=1)
        self.suspicious_ips[ip] = [
            t for t in self.suspicious_ips[ip] if t > cutoff
        ]
        
        # Auto-block if too many threats from same IP
        if len(self.suspicious_ips[ip]) >= 10:
            self.blocked_ips.add(ip)
            logger.warning(f"Auto-blocked IP {ip} due to repeated threats")
        
        logger.warning(
            f"WAF threat detected",
            ip=ip,
            rule=rule.name,
            reason=rule.block_reason.value,
            level=rule.threat_level.value
        )
    
    def _detect_anomaly(self, request: Request, ip: str) -> Optional[Dict]:
        """Detect anomalous request patterns"""
        # Check request rate from IP
        recent_requests = len([
            f for f in self.request_history
            if f.ip == ip and f.timestamp > datetime.utcnow() - timedelta(minutes=1)
        ])
        
        if recent_requests > 100:  # More than 100 requests per minute
            return {
                "blocked": True,
                "reason": BlockReason.RATE_LIMIT.value,
                "threat_level": ThreatLevel.MEDIUM.value,
                "details": f"Rate limit exceeded: {recent_requests} requests/min"
            }
        
        return None
    
    def _record_fingerprint(self, request: Request, ip: str):
        """Record request fingerprint for analysis"""
        fingerprint = RequestFingerprint(
            ip=ip,
            user_agent=request.headers.get("user-agent", ""),
            path=str(request.url.path),
            method=request.method,
            headers_hash=hashlib.md5(
                str(sorted(request.headers.items())).encode()
            ).hexdigest()[:16]
        )
        
        self.request_history.append(fingerprint)
        
        # Keep only last 10000 fingerprints
        if len(self.request_history) > 10000:
            self.request_history = self.request_history[-10000:]
    
    def unblock_ip(self, ip: str) -> bool:
        """Manually unblock an IP address"""
        if ip in self.blocked_ips:
            self.blocked_ips.discard(ip)
            self.suspicious_ips.pop(ip, None)
            logger.info(f"Manually unblocked IP {ip}")
            return True
        return False
    
    def get_stats(self) -> Dict:
        """Get WAF statistics"""
        return {
            "total_rules": len(self.rules),
            "enabled_rules": sum(1 for r in self.rules if r.enabled),
            "blocked_ips": len(self.blocked_ips),
            "suspicious_ips": len(self.suspicious_ips),
            "request_history_size": len(self.request_history),
            "rules_by_threat_level": {
                level.value: sum(
                    1 for r in self.rules 
                    if r.threat_level == level and r.enabled
                )
                for level in ThreatLevel
            }
        }


class WAFMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware for WAF protection"""
    
    def __init__(self, app, waf_engine: Optional[WAFEngine] = None):
        super().__init__(app)
        self.waf = waf_engine or WAFEngine()
    
    async def dispatch(self, request: Request, call_next):
        """Process request through WAF"""
        # Skip health checks and static assets
        if request.url.path in ["/health", "/live", "/ready", "/metrics"]:
            return await call_next(request)
        
        # Analyze request
        threat = self.waf.analyze_request(request)
        
        if threat:
            logger.warning(
                f"WAF blocked request",
                path=request.url.path,
                reason=threat["reason"],
                level=threat["threat_level"]
            )
            
            return JSONResponse(
                status_code=403,
                content={
                    "error": "Request blocked by security policy",
                    "reason": threat["reason"],
                    "request_id": getattr(request.state, "request_id", "unknown")
                }
            )
        
        return await call_next(request)


# Global WAF instance
_waf_engine: Optional[WAFEngine] = None


def get_waf_engine() -> WAFEngine:
    """Get or create global WAF engine"""
    global _waf_engine
    if _waf_engine is None:
        _waf_engine = WAFEngine()
    return _waf_engine


def reset_waf_engine():
    """Reset WAF engine (for testing)"""
    global _waf_engine
    _waf_engine = None
