# Security Report for SourceSage App Marketplace v0.2.0

## Executive Summary

This document outlines the comprehensive security measures implemented in the SourceSage App Marketplace v0.2.0 release. The platform implements defense-in-depth with multiple security layers.

---

## 🔐 Security Features

### 1. Authentication & Authorization

#### JWT Token Security
- **Algorithm:** HS256 with secure secret (min 32 chars)
- **Claims:** exp, iat, type, jti (unique token ID)
- **Expiration:** Configurable (default 60 minutes)
- **Validation:** Token type checking, signature verification

#### API Key Management
- **Format:** `ss_` prefix + 48 character random string
- **Storage:** HMAC-SHA256 hashed (never store plain keys)
- **Rotation:** Zero-downtime key rotation support
- **Expiration:** Configurable TTL per key
- **Revocation:** Immediate revocation capability

#### Admin Authentication
- API key required for admin endpoints
- Optional request signing (HMAC-SHA256)
- Timestamp-based signature expiration (60 seconds)
- IP allowlist support for admin access

### 2. Input Validation & Sanitization

#### SQL Injection Prevention
- Parameterized queries via Supabase/postgREST
- Search query sanitization
- SQL keyword filtering
- Special character escaping
- Length limiting (100 chars max for search)

#### XSS Prevention
- HTML sanitization with Bleach
- Allowed tags whitelist: `p, strong, em, ul, ol, li, br, h1-h4`
- Content Security Policy headers
- Output encoding for all user content

#### File Upload Security
- MIME type validation
- Content-type verification
- File extension blacklist
- Size limits (2MB icons, 5MB screenshots)
- Magic number validation

### 3. Request Security

#### Rate Limiting
- **Public endpoints:** 100 requests/minute
- **Admin endpoints:** 30 requests/minute
- **Batch operations:** 10 requests/minute
- **Implementation:** Token bucket algorithm
- **Storage:** Redis in production, memory fallback

#### Brute Force Protection
- Account lockout after 5 failed attempts
- Progressive delay between attempts
- IP-based tracking
- Automatic unlock after 15 minutes

#### Request Signing
- HMAC-SHA256 signatures
- Timestamp validation (60 second window)
- Payload integrity verification
- Required for DELETE operations in production

### 4. Network Security

#### CORS Configuration
- Whitelist-based origin validation
- Credentials support
- Preflight handling
- Exposed headers for rate limiting

#### Security Headers
| Header | Value | Purpose |
|--------|-------|---------|
| X-Content-Type-Options | nosniff | Prevent MIME sniffing |
| X-Frame-Options | DENY | Prevent clickjacking |
| X-XSS-Protection | 1; mode=block | XSS filter |
| Referrer-Policy | strict-origin-when-cross-origin | Control referrer |
| Permissions-Policy | Restricted | Limit browser APIs |
| Content-Security-Policy | Configured | XSS prevention |
| Strict-Transport-Security | max-age=31536000 | HTTPS enforcement |

#### IP Allowlisting
- CIDR notation support
- Admin endpoint protection
- Logging of blocked attempts
- Configurable per environment

### 5. Data Protection

#### Database Security
- Row-Level Security (RLS) policies
- Column-level encryption for PII
- Audit logging for sensitive operations
- Connection pooling with SSL

#### Secrets Management
- Environment variable based
- No hardcoded secrets
- Auto-generation for development only
- Minimum length enforcement

#### Encryption
- HTTPS/TLS 1.3 for all traffic
- Database connections encrypted
- API keys hashed with SHA-256
- Request signatures with HMAC-SHA256

### 6. Monitoring & Auditing

#### Audit Logging
- All admin actions logged
- Before/after state tracking
- User attribution
- Timestamp and IP recording

#### Security Event Logging
- Authentication attempts
- Rate limit hits
- IP allowlist blocks
- Suspicious activity

#### Distributed Tracing
- OpenTelemetry integration
- Request correlation IDs
- Cross-service tracing
- Performance monitoring

---

## 🛡️ Defense in Depth

```
┌─────────────────────────────────────────────────────────────┐
│ Layer 1: Network                                            │
│ - HTTPS/TLS 1.3                                             │
│ - CORS restrictions                                         │
│ - Security headers                                          │
│ - IP allowlisting                                           │
├─────────────────────────────────────────────────────────────┤
│ Layer 2: Application                                        │
│ - Input validation (Pydantic)                               │
│ - Input sanitization (Bleach)                               │
│ - Rate limiting                                             │
│ - Request signing                                           │
├─────────────────────────────────────────────────────────────┤
│ Layer 3: Authentication                                     │
│ - JWT with secure defaults                                  │
│ - API key management                                        │
│ - Token expiration                                          │
│ - Role-based access control                                 │
├─────────────────────────────────────────────────────────────┤
│ Layer 4: Database                                           │
│ - Row-Level Security (RLS)                                  │
│ - Parameterized queries                                     │
│ - Connection pooling                                        │
│ - Audit logging                                             │
├─────────────────────────────────────────────────────────────┤
│ Layer 5: Infrastructure                                     │
│ - Secrets management                                        │
│ - Network segmentation                                      │
│ - Backup encryption                                         │
│ - Disaster recovery                                         │
└─────────────────────────────────────────────────────────────┘
```

---

## 🔒 Security Checklist

### Pre-Deployment

- [ ] All secrets configured via environment variables
- [ ] SECRET_KEY is at least 32 characters
- [ ] ADMIN_API_KEY is at least 32 characters
- [ ] ENVIRONMENT set to "production"
- [ ] CORS_ORIGINS configured with specific domains (no "*")
- [ ] SENTRY_DSN configured
- [ ] REDIS_URL configured (for rate limiting)
- [ ] ADMIN_IP_ALLOWLIST configured (optional but recommended)
- [ ] Database migrations applied
- [ ] RLS policies enabled

### Runtime Security

- [ ] Rate limiting active
- [ ] Request signing enforced for deletes
- [ ] Security headers present
- [ ] HTTPS only
- [ ] Logging enabled
- [ ] Tracing configured
- [ ] Metrics collection active

---

## 🚨 Security Incident Response

### If Security Issue Detected

1. **Immediate (0-15 minutes)**
   - Enable maintenance mode
   - Preserve logs and evidence
   - Notify security team

2. **Assessment (15-60 minutes)**
   - Determine scope of breach
   - Identify affected systems
   - Document findings

3. **Containment (1-4 hours)**
   - Rotate all secrets
   - Revoke API keys
   - Block suspicious IPs

4. **Recovery (4-24 hours)**
   - Restore from clean backup
   - Verify data integrity
   - Resume service

5. **Post-Incident (24+ hours)**
   - Update security measures
   - Document lessons learned
   - Schedule security review

### Emergency Contacts

| Role | Contact | Response Time |
|------|---------|---------------|
| Security Team | security@sourcesage.co | Immediate |
| Engineering Lead | eng-lead@sourcesage.co | 1 hour |
| On-Call Engineer | oncall@sourcesage.co | 15 minutes |

---

## 🔍 Security Testing

### Automated Tests

```bash
# Run security tests
pytest backend/tests/test_security.py -v

# Run all tests with coverage
pytest backend/tests/ --cov=app --cov-report=html

# Security scan dependencies
pip-audit

# Static analysis
bandit -r backend/app
```

### Manual Security Checks

```bash
# Check security headers
curl -I https://your-domain.com/health

# Test rate limiting
for i in {1..110}; do curl -s https://your-domain.com/marketplace/apps; done

# Test XSS protection
curl "https://your-domain.com/marketplace/apps?search=<script>alert(1)</script>"

# Verify no secrets in response
curl https://your-domain.com/ | grep -i "secret\|key\|password"

# Test SQL injection protection
curl "https://your-domain.com/marketplace/apps?search='; DROP TABLE apps; --"
```

---

## 📋 Vulnerability Disclosure

### Reporting Security Issues

If you discover a security vulnerability, please report it to:

- **Email:** security@sourcesage.co
- **Subject:** [SECURITY] Marketplace Vulnerability
- **Include:**
  - Description of vulnerability
  - Steps to reproduce
  - Potential impact
  - Suggested fix (if any)

### Response Timeline

- **Acknowledgment:** Within 24 hours
- **Initial Assessment:** Within 72 hours
- **Fix Timeline:** Based on severity
  - Critical: 7 days
  - High: 30 days
  - Medium: 90 days
  - Low: Next release

---

## 📚 Security Resources

- [OWASP Top 10](https://owasp.org/www-project-top-ten/)
- [FastAPI Security](https://fastapi.tiangolo.com/tutorial/security/)
- [Supabase Security](https://supabase.com/docs/guides/security)
- [Vercel Security](https://vercel.com/docs/concepts/edge-network/security)

---

## 🔐 Secrets Management Best Practices

### For Production

1. **Use a secrets manager** (AWS Secrets Manager, Azure Key Vault, HashiCorp Vault)
2. **Rotate keys regularly** (every 90 days recommended)
3. **Monitor for leaks** using GitHub secret scanning
4. **Never commit .env files**
5. **Use different keys per environment**

### Environment Variable Template

```bash
# Required
SECRET_KEY=$(openssl rand -base64 32)
ADMIN_API_KEY=$(openssl rand -base64 32)
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_KEY=your-anon-key
SUPABASE_SERVICE_KEY=your-service-key

# Security
ENVIRONMENT=production
CORS_ORIGINS=https://yourdomain.com,https://app.yourdomain.com
ADMIN_IP_ALLOWLIST=10.0.0.0/8,192.168.1.0/24

# Monitoring
SENTRY_DSN=https://...@sentry.io/...
```

---

## ✅ Security Audit Results

| Category | Status | Notes |
|----------|--------|-------|
| Secrets Management | ✅ PASS | No hardcoded secrets |
| Authentication | ✅ PASS | JWT with secure defaults |
| Authorization | ✅ PASS | Role-based access control |
| Input Validation | ✅ PASS | Pydantic + custom sanitization |
| Output Encoding | ✅ PASS | HTML sanitization |
| SQL Injection | ✅ PASS | Parameterized queries |
| XSS | ✅ PASS | Content Security Policy |
| CSRF | ✅ PASS | Token-based protection |
| Rate Limiting | ✅ PASS | Configured per endpoint |
| Security Headers | ✅ PASS | All recommended headers |
| Logging | ✅ PASS | Security event logging |
| Error Handling | ✅ PASS | No information leakage |
| Encryption | ✅ PASS | TLS 1.3, encrypted storage |
| Audit Trail | ✅ PASS | Comprehensive logging |

---

*This security report was generated for SourceSage App Marketplace v0.2.0*
*Last updated: 2026-03-07*
