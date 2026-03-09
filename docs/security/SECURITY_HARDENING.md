# Security Hardening Guide for App Marketplace

## Overview

This guide provides comprehensive security hardening recommendations for the SourceSage App Marketplace platform.

## 🔐 Authentication & Authorization

### JWT Security Enhancements

1. **Use RS256 instead of HS256** for better security:
```python
# Generate key pair
openssl genrsa -out private.pem 2048
openssl rsa -in private.pem -pubout -out public.pem
```

2. **Implement refresh token rotation**:
```python
class RefreshTokenManager:
    def rotate(self, old_token: str) -> Tuple[str, str]:
        # Validate old token
        # Generate new token pair
        # Blacklist old token
        pass
```

3. **Add device fingerprinting**:
```python
def generate_device_fingerprint(request: Request) -> str:
    components = [
        request.headers.get("User-Agent", ""),
        request.headers.get("Accept-Language", ""),
        request.client.host if request.client else "",
    ]
    return hashlib.sha256("|".join(components).encode()).hexdigest()[:16]
```

### API Key Security

1. **Implement key versioning**:
```python
class APIKeyVersion:
    V1 = "v1"  # Current
    V2 = "v2"  # Next rotation
    
    @classmethod
    def validate(cls, key: str) -> bool:
        version = key.split("_")[1]
        return version in [cls.V1, cls.V2]
```

2. **Add key usage analytics**:
```python
@dataclass
class APIKeyUsage:
    key_id: str
    requests_count: int
    last_used: datetime
    unique_ips: Set[str]
    error_rate: float
```

## 🛡️ Input Validation

### Enhanced Sanitization

1. **Content Security Policy for user-generated content**:
```python
ALLOWED_HTML_TAGS = {
    'p', 'br', 'strong', 'em', 'u', 'h1', 'h2', 'h3', 'h4',
    'ul', 'ol', 'li', 'a', 'img', 'code', 'pre', 'blockquote'
}

ALLOWED_HTML_ATTRIBUTES = {
    'a': ['href', 'title'],
    'img': ['src', 'alt', 'width', 'height'],
    '*': ['class']
}
```

2. **Advanced SQL injection prevention**:
```python
class SQLInjectionDetector:
    DANGEROUS_PATTERNS = [
        r"(\%27)|(\')|(\-\-)|(\%23)|(#)",
        r"((\%3D)|(=))[^\n]*((\%27)|(\')|(\-\-)|(\%3B)|(;))",
        r"\w*((\%27)|(\'))((\%6F)|o|(\%4F))((\%72)|r|(\%52))",
        r"((\%27)|(\'))union",
        r"exec(\s|\+)+(s|x)p\w+",
        r"UNION\s+SELECT",
        r"INSERT\s+INTO",
        r"DELETE\s+FROM",
        r"DROP\s+TABLE",
    ]
    
    @classmethod
    def is_safe(cls, query: str) -> bool:
        for pattern in cls.DANGEROUS_PATTERNS:
            if re.search(pattern, query, re.IGNORECASE):
                return False
        return True
```

## 🌐 Network Security

### CORS Configuration

```python
# Strict CORS for production
CORS_CONFIG = {
    "allow_origins": [
        "https://sourcesage.co",
        "https://app.sourcesage.co",
        "https://admin.sourcesage.co",
    ],
    "allow_credentials": True,
    "allow_methods": ["GET", "POST", "PUT", "DELETE"],
    "allow_headers": [
        "Authorization",
        "Content-Type",
        "X-Request-ID",
        "X-CSRF-Token",
    ],
    "max_age": 600,
}
```

### Rate Limiting Strategy

```python
TIERED_RATE_LIMITS = {
    "anonymous": {"requests": 30, "window": 60},
    "authenticated": {"requests": 100, "window": 60},
    "premium": {"requests": 1000, "window": 60},
    "admin": {"requests": 200, "window": 60},
}
```

## 📊 Monitoring & Alerting

### Security Event Types

```python
class SecurityEvent:
    SUSPICIOUS_LOGIN = "suspicious_login"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    SQL_INJECTION_ATTEMPT = "sql_injection_attempt"
    XSS_ATTEMPT = "xss_attempt"
    CSRF_VIOLATION = "csrf_violation"
    PRIVILEGE_ESCALATION = "privilege_escalation"
    DATA_EXFILTRATION = "data_exfiltration"
```

### Automated Response Actions

```python
class SecurityResponse:
    async def handle_threat(self, event: SecurityEvent):
        actions = {
            SecurityEvent.SQL_INJECTION_ATTEMPT: self.block_ip,
            SecurityEvent.RATE_LIMIT_EXCEEDED: self.throttle_ip,
            SecurityEvent.SUSPICIOUS_LOGIN: self.require_2fa,
        }
        
        if event.type in actions:
            await actions[event.type](event)
    
    async def block_ip(self, event: SecurityEvent, duration: int = 3600):
        await redis.setex(f"blocked:{event.ip}", duration, "1")
```

## 🔒 Data Protection

### Encryption at Rest

```python
from cryptography.fernet import Fernet

class FieldEncryption:
    def __init__(self, key: bytes):
        self.cipher = Fernet(key)
    
    def encrypt_pii(self, value: str) -> str:
        return self.cipher.encrypt(value.encode()).decode()
    
    def decrypt_pii(self, value: str) -> str:
        return self.cipher.decrypt(value.encode()).decode()
```

### Database Security

```sql
-- Row Level Security policies
ALTER TABLE apps ENABLE ROW LEVEL SECURITY;

-- Policy: Users can only see published apps
CREATE POLICY apps_select_policy ON apps
    FOR SELECT
    USING (status = 'published' OR auth.uid() = owner_id);

-- Policy: Only admins can modify apps
CREATE POLICY apps_modify_policy ON apps
    FOR ALL
    USING (auth.uid() IN (SELECT user_id FROM admin_users));
```

## 🚨 Incident Response

### Security Incident Playbook

1. **Detection Phase** (0-5 minutes)
   - Automated alerts trigger
   - Initial triage by monitoring system
   - Page on-call engineer

2. **Assessment Phase** (5-15 minutes)
   - Verify incident scope
   - Identify affected systems
   - Determine severity level

3. **Containment Phase** (15-60 minutes)
   - Isolate affected systems
   - Block malicious IPs
   - Rotate compromised credentials

4. **Eradication Phase** (1-4 hours)
   - Remove attacker access
   - Patch vulnerabilities
   - Clean affected data

5. **Recovery Phase** (4-24 hours)
   - Restore from clean backups
   - Verify system integrity
   - Resume normal operations

6. **Post-Incident** (24+ hours)
   - Document lessons learned
   - Update security measures
   - Conduct team retrospective

## 🧪 Security Testing

### Automated Security Tests

```python
# tests/test_security_advanced.py

class TestSecurityAdvanced:
    async def test_sql_injection_protection(self, client):
        payloads = [
            "' OR '1'='1",
            "'; DROP TABLE apps; --",
            "1 UNION SELECT * FROM admin_users",
        ]
        
        for payload in payloads:
            response = await client.get(f"/apps?search={payload}")
            assert response.status_code != 200 or "error" in response.json()
    
    async def test_xss_protection(self, client):
        xss_payload = "<script>alert('xss')</script>"
        
        response = await client.post("/admin/apps", json={
            "name": xss_payload,
            "description": "Test"
        })
        
        # Verify script tags are sanitized
        assert "<script>" not in response.text
    
    async def test_csrf_protection(self, client):
        # Request without CSRF token should fail
        response = await client.post("/admin/apps", json={
            "name": "Test App"
        }, headers={"X-CSRF-Token": "invalid"})
        
        assert response.status_code == 403
```

### Penetration Testing Checklist

- [ ] Authentication bypass attempts
- [ ] Session management testing
- [ ] Input validation testing
- [ ] SQL injection testing
- [ ] XSS testing (stored, reflected, DOM)
- [ ] CSRF testing
- [ ] Authorization testing
- [ ] File upload security
- [ ] API security testing
- [ ] Rate limiting validation

## 📋 Compliance Checklist

### GDPR Compliance

- [ ] Data minimization implemented
- [ ] Right to erasure supported
- [ ] Data portability enabled
- [ ] Consent management system
- [ ] Privacy policy updated
- [ ] Data processing agreements

### SOC 2 Compliance

- [ ] Access controls documented
- [ ] Change management process
- [ ] Monitoring and logging
- [ ] Incident response plan
- [ ] Regular security audits
- [ ] Employee security training

## 🔧 Security Tools Integration

### Recommended Tools

| Category | Tool | Purpose |
|----------|------|---------|
| SAST | SonarQube | Static code analysis |
| DAST | OWASP ZAP | Dynamic security testing |
| Secrets | TruffleHog | Secrets detection |
| Dependencies | Snyk | Vulnerability scanning |
| Container | Trivy | Container security |
| IaC | Checkov | Terraform security |

### GitHub Security Features

```yaml
# .github/dependabot.yml
version: 2
updates:
  - package-ecosystem: "pip"
    directory: "/backend"
    schedule:
      interval: "daily"
    open-pull-requests-limit: 10
    
  - package-ecosystem: "npm"
    directory: "/frontend"
    schedule:
      interval: "daily"
    open-pull-requests-limit: 10
```

## 📚 Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [CWE Top 25](https://cwe.mitre.org/top25/)
- [NIST Cybersecurity Framework](https://www.nist.gov/cyberframework)
- [SANS Top 25](https://www.sans.org/top25-software-errors/)
