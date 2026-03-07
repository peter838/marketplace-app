"""
Bot Detection and CAPTCHA Integration Points

Provides bot detection using multiple signals and integration points
for CAPTCHA services (reCAPTCHA, hCaptcha, Cloudflare Turnstile).
"""
import re
import json
import hashlib
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict
import asyncio

from app.core.logging import get_logger

logger = get_logger(__name__)


class BotRiskLevel(str, Enum):
    """Risk level for bot detection."""
    HUMAN = "human"
    LIKELY_HUMAN = "likely_human"
    UNKNOWN = "unknown"
    LIKELY_BOT = "likely_bot"
    DEFINITELY_BOT = "definitely_bot"


class BotCategory(str, Enum):
    """Categories of bots."""
    SCRAPER = "scraper"
    CRAWLER = "crawler"
    SPAM = "spam"
    ABUSIVE = "abusive"
    DDOS = "ddos"
    CREDENTIAL_STUFFING = "credential_stuffing"
    CARDING = "carding"
    ACCOUNT_CREATION = "account_creation"


@dataclass
class BotDetectionResult:
    """Result of bot detection analysis."""
    risk_level: BotRiskLevel
    confidence: float  # 0.0 to 1.0
    score: float  # 0.0 to 100.0 (higher = more likely bot)
    signals: Dict[str, Any]
    category: Optional[BotCategory]
    requires_captcha: bool
    requires_challenge: bool
    challenge_type: Optional[str]
    reason: str
    recommendations: List[str]


@dataclass
class RequestFingerprint:
    """Fingerprint of a request for bot detection."""
    ip_address: str
    user_agent: str
    headers: Dict[str, str]
    path: str
    method: str
    timestamp: datetime
    request_id: str


class BotDetector:
    """
    Advanced bot detection using multiple signals.
    
    Features:
    - Behavioral analysis
    - Fingerprinting
    - Rate pattern analysis
    - Known bot signatures
    - CAPTCHA integration points
    """
    
    # Known good bot signatures (search engines, etc.)
    GOOD_BOTS: List[str] = [
        "googlebot",
        "bingbot",
        "slurp",  # Yahoo
        "duckduckbot",
        "baiduspider",
        "yandexbot",
        "facebookexternalhit",
        "twitterbot",
        "linkedinbot",
    ]
    
    # Known bad bot signatures
    BAD_BOT_SIGNATURES: List[str] = [
        "scraper",
        "crawler",
        "spider",
        "bot",
        "curl",
        "wget",
        "python-requests",
        "scrapy",
        "httpclient",
        "java/",
        "php/",
    ]
    
    # Suspicious header patterns
    SUSPICIOUS_HEADERS: Dict[str, List[str]] = {
        "missing": ["user-agent", "accept", "accept-language"],
        "suspicious_values": {
            "user-agent": ["", "null", "undefined", "-"],
        },
    }
    
    # Rate limits for scoring
    REQUEST_THRESHOLDS = {
        "per_minute": 60,
        "per_hour": 1000,
        "per_day": 5000,
    }
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._request_history: Dict[str, List[datetime]] = defaultdict(list)
        self._ip_reputation: Dict[str, Dict[str, Any]] = {}
        self._captcha_config = {
            "enabled": False,
            "provider": None,  # "recaptcha", "hcaptcha", "turnstile"
            "site_key": None,
            "secret_key": None,
            "threshold": 0.5,  # Score threshold for requiring CAPTCHA
        }
    
    def configure_captcha(
        self,
        provider: str,
        site_key: str,
        secret_key: str,
        threshold: float = 0.5,
    ) -> None:
        """Configure CAPTCHA integration."""
        self._captcha_config = {
            "enabled": True,
            "provider": provider,
            "site_key": site_key,
            "secret_key": secret_key,
            "threshold": threshold,
        }
        logger.info("CAPTCHA configured", provider=provider)
    
    def analyze(
        self,
        ip_address: str,
        user_agent: str,
        headers: Dict[str, str],
        path: str = "/",
        method: str = "GET",
        request_id: str = "",
        body_size: int = 0,
    ) -> BotDetectionResult:
        """
        Analyze a request for bot indicators.
        
        Returns:
            BotDetectionResult with analysis and recommendations
        """
        fingerprint = RequestFingerprint(
            ip_address=ip_address,
            user_agent=user_agent,
            headers=headers,
            path=path,
            method=method,
            timestamp=datetime.utcnow(),
            request_id=request_id,
        )
        
        signals: Dict[str, Any] = {}
        score = 0.0
        
        # 1. User agent analysis
        ua_result = self._analyze_user_agent(user_agent)
        signals["user_agent"] = ua_result
        score += ua_result.get("score", 0)
        
        # 2. Header analysis
        header_result = self._analyze_headers(headers)
        signals["headers"] = header_result
        score += header_result.get("score", 0)
        
        # 3. Rate analysis
        rate_result = self._analyze_rate(ip_address)
        signals["rate"] = rate_result
        score += rate_result.get("score", 0)
        
        # 4. Behavioral analysis
        behavior_result = self._analyze_behavior(fingerprint)
        signals["behavior"] = behavior_result
        score += behavior_result.get("score", 0)
        
        # 5. IP reputation
        reputation_result = self._check_ip_reputation(ip_address)
        signals["reputation"] = reputation_result
        score += reputation_result.get("score", 0)
        
        # Calculate final score and risk level
        final_score = min(score, 100.0)
        risk_level = self._determine_risk_level(final_score, signals)
        confidence = self._calculate_confidence(signals)
        category = self._determine_category(signals)
        
        # Determine if CAPTCHA is required
        requires_captcha = self._should_require_captcha(risk_level, final_score)
        requires_challenge = risk_level in (BotRiskLevel.LIKELY_BOT, BotRiskLevel.DEFINITELY_BOT)
        
        # Generate reason and recommendations
        reason = self._generate_reason(risk_level, signals)
        recommendations = self._generate_recommendations(risk_level, signals)
        
        # Store request for future analysis
        self._store_request(ip_address, fingerprint.timestamp)
        
        result = BotDetectionResult(
            risk_level=risk_level,
            confidence=confidence,
            score=final_score,
            signals=signals,
            category=category,
            requires_captcha=requires_captcha,
            requires_challenge=requires_challenge,
            challenge_type=self._get_challenge_type(risk_level) if requires_challenge else None,
            reason=reason,
            recommendations=recommendations,
        )
        
        if risk_level in (BotRiskLevel.LIKELY_BOT, BotRiskLevel.DEFINITELY_BOT):
            logger.warning(
                "Potential bot detected",
                ip_address=ip_address,
                risk_level=risk_level.value,
                score=final_score,
                category=category.value if category else None,
            )
        
        return result
    
    def _analyze_user_agent(self, user_agent: str) -> Dict[str, Any]:
        """Analyze user agent for bot indicators."""
        result = {
            "user_agent": user_agent[:200],  # Truncate for logging
            "score": 0,
            "is_known_bot": False,
            "is_good_bot": False,
            "indicators": [],
        }
        
        if not user_agent:
            result["score"] += 30
            result["indicators"].append("empty_user_agent")
            return result
        
        ua_lower = user_agent.lower()
        
        # Check for good bots
        for bot in self.GOOD_BOTS:
            if bot in ua_lower:
                result["is_known_bot"] = True
                result["is_good_bot"] = True
                result["indicators"].append(f"good_bot:{bot}")
                # Good bots get negative score (less likely to be malicious)
                result["score"] -= 20
                return result
        
        # Check for bad bot signatures
        for signature in self.BAD_BOT_SIGNATURES:
            if signature in ua_lower:
                result["is_known_bot"] = True
                result["indicators"].append(f"bot_signature:{signature}")
                result["score"] += 15
        
        # Check for automation tools
        automation_tools = ["selenium", "phantomjs", "puppeteer", "playwright", "headless"]
        for tool in automation_tools:
            if tool in ua_lower:
                result["indicators"].append(f"automation:{tool}")
                result["score"] += 25
        
        # Check for realistic browser UA
        if not any(x in ua_lower for x in ["mozilla", "chrome", "safari", "firefox", "edge"]):
            result["indicators"].append("non_browser_ua")
            result["score"] += 20
        
        return result
    
    def _analyze_headers(self, headers: Dict[str, str]) -> Dict[str, Any]:
        """Analyze headers for bot indicators."""
        result = {
            "score": 0,
            "missing_headers": [],
            "suspicious_headers": [],
        }
        
        headers_lower = {k.lower(): v for k, v in headers.items()}
        
        # Check for missing headers
        for header in self.SUSPICIOUS_HEADERS["missing"]:
            if header not in headers_lower:
                result["missing_headers"].append(header)
                result["score"] += 10
        
        # Check for suspicious values
        for header, bad_values in self.SUSPICIOUS_HEADERS["suspicious_values"].items():
            value = headers_lower.get(header, "")
            if value.lower() in bad_values:
                result["suspicious_headers"].append(f"{header}={value}")
                result["score"] += 15
        
        # Check for proper Accept header
        accept = headers_lower.get("accept", "")
        if "text/html" not in accept and "*/*" not in accept:
            result["suspicious_headers"].append("unusual_accept")
            result["score"] += 5
        
        # Check for Referer on non-initial requests
        # (This is context-dependent, so lower weight)
        if "referer" not in headers_lower:
            result["missing_headers"].append("referer")
            result["score"] += 3
        
        return result
    
    def _analyze_rate(self, ip_address: str) -> Dict[str, Any]:
        """Analyze request rate for bot indicators."""
        result = {
            "score": 0,
            "requests_per_minute": 0,
            "requests_per_hour": 0,
            "is_rate_limit_exceeded": False,
        }
        
        now = datetime.utcnow()
        history = self._request_history.get(ip_address, [])
        
        # Clean old entries
        history = [t for t in history if now - t < timedelta(hours=1)]
        
        # Count requests in different windows
        minute_ago = now - timedelta(minutes=1)
        hour_ago = now - timedelta(hours=1)
        
        rpm = sum(1 for t in history if t > minute_ago)
        rph = len(history)
        
        result["requests_per_minute"] = rpm
        result["requests_per_hour"] = rph
        
        # Score based on rate
        if rpm > self.REQUEST_THRESHOLDS["per_minute"]:
            result["score"] += 30
            result["is_rate_limit_exceeded"] = True
        elif rpm > self.REQUEST_THRESHOLDS["per_minute"] / 2:
            result["score"] += 15
        
        if rph > self.REQUEST_THRESHOLDS["per_hour"]:
            result["score"] += 20
        
        return result
    
    def _analyze_behavior(self, fingerprint: RequestFingerprint) -> Dict[str, Any]:
        """Analyze behavioral patterns."""
        result = {
            "score": 0,
            "patterns": [],
        }
        
        # Check for suspicious paths
        suspicious_paths = ["/admin", "/wp-admin", "/config", "/.env", "/api/internal"]
        for path in suspicious_paths:
            if path in fingerprint.path.lower():
                result["patterns"].append(f"suspicious_path:{path}")
                result["score"] += 10
        
        # Check for API abuse patterns
        if fingerprint.path.startswith("/api/") and fingerprint.method == "POST":
            # High volume of POSTs to API endpoints
            result["patterns"].append("api_post")
            result["score"] += 5
        
        return result
    
    def _check_ip_reputation(self, ip_address: str) -> Dict[str, Any]:
        """Check IP reputation."""
        result = {
            "score": 0,
            "is_known_bad": False,
            "reputation_data": None,
        }
        
        # Check local reputation cache
        reputation = self._ip_reputation.get(ip_address)
        if reputation:
            result["reputation_data"] = reputation
            if reputation.get("is_blocked", False):
                result["is_known_bad"] = True
                result["score"] += 50
            elif reputation.get("abuse_score", 0) > 50:
                result["score"] += 25
        
        return result
    
    def _determine_risk_level(self, score: float, signals: Dict[str, Any]) -> BotRiskLevel:
        """Determine risk level from score."""
        # Check for good bot override
        if signals.get("user_agent", {}).get("is_good_bot"):
            return BotRiskLevel.HUMAN
        
        if score >= 80:
            return BotRiskLevel.DEFINITELY_BOT
        elif score >= 60:
            return BotRiskLevel.LIKELY_BOT
        elif score >= 40:
            return BotRiskLevel.UNKNOWN
        elif score >= 20:
            return BotRiskLevel.LIKELY_HUMAN
        else:
            return BotRiskLevel.HUMAN
    
    def _calculate_confidence(self, signals: Dict[str, Any]) -> float:
        """Calculate confidence in the detection result."""
        # More signals = higher confidence
        signal_count = len([s for s in signals.values() if s.get("score", 0) > 0])
        return min(0.5 + (signal_count * 0.1), 1.0)
    
    def _determine_category(self, signals: Dict[str, Any]) -> Optional[BotCategory]:
        """Determine bot category from signals."""
        patterns = signals.get("behavior", {}).get("patterns", [])
        
        if any("suspicious_path" in p for p in patterns):
            return BotCategory.SCANNER
        
        if signals.get("rate", {}).get("is_rate_limit_exceeded"):
            return BotCategory.DDOS
        
        if any("api_post" in p for p in patterns):
            return BotCategory.ABUSIVE
        
        return None
    
    def _should_require_captcha(self, risk_level: BotRiskLevel, score: float) -> bool:
        """Determine if CAPTCHA should be required."""
        if not self._captcha_config["enabled"]:
            return False
        
        threshold = self._captcha_config["threshold"] * 100
        return score >= threshold or risk_level in (BotRiskLevel.LIKELY_BOT, BotRiskLevel.DEFINITELY_BOT)
    
    def _get_challenge_type(self, risk_level: BotRiskLevel) -> str:
        """Get appropriate challenge type for risk level."""
        if risk_level == BotRiskLevel.DEFINITELY_BOT:
            return "block"
        elif self._captcha_config["enabled"]:
            return f"captcha:{self._captcha_config['provider']}"
        else:
            return "rate_limit"
    
    def _generate_reason(self, risk_level: BotRiskLevel, signals: Dict[str, Any]) -> str:
        """Generate human-readable reason."""
        reasons = []
        
        if signals.get("user_agent", {}).get("indicators"):
            reasons.append("suspicious user agent")
        
        if signals.get("headers", {}).get("missing_headers"):
            reasons.append("missing headers")
        
        if signals.get("rate", {}).get("is_rate_limit_exceeded"):
            reasons.append("rate limit exceeded")
        
        if not reasons:
            return f"Risk level: {risk_level.value}"
        
        return f"Detected: {', '.join(reasons)}"
    
    def _generate_recommendations(self, risk_level: BotRiskLevel, signals: Dict[str, Any]) -> List[str]:
        """Generate security recommendations."""
        recommendations = []
        
        if risk_level == BotRiskLevel.DEFINITELY_BOT:
            recommendations.extend([
                "block_ip",
                "log_incident",
                "alert_security_team",
            ])
        elif risk_level == BotRiskLevel.LIKELY_BOT:
            recommendations.extend([
                "require_captcha",
                "rate_limit",
                "monitor_closely",
            ])
        elif risk_level == BotRiskLevel.UNKNOWN:
            recommendations.extend([
                "monitor",
                "consider_captcha",
            ])
        
        return recommendations
    
    def _store_request(self, ip_address: str, timestamp: datetime) -> None:
        """Store request timestamp for rate analysis."""
        self._request_history[ip_address].append(timestamp)
        
        # Clean old entries periodically
        if len(self._request_history[ip_address]) % 100 == 0:
            cutoff = datetime.utcnow() - timedelta(hours=1)
            self._request_history[ip_address] = [
                t for t in self._request_history[ip_address] if t > cutoff
            ]
    
    async def verify_captcha(self, token: str, remote_ip: str) -> bool:
        """
        Verify CAPTCHA token with configured provider.
        
        This is an integration point - actual implementation depends on provider.
        """
        if not self._captcha_config["enabled"]:
            return True
        
        provider = self._captcha_config["provider"]
        secret_key = self._captcha_config["secret_key"]
        
        if provider == "recaptcha":
            return await self._verify_recaptcha(token, remote_ip, secret_key)
        elif provider == "hcaptcha":
            return await self._verify_hcaptcha(token, remote_ip, secret_key)
        elif provider == "turnstile":
            return await self._verify_turnstile(token, remote_ip, secret_key)
        else:
            logger.error("Unknown CAPTCHA provider", provider=provider)
            return False
    
    async def _verify_recaptcha(self, token: str, remote_ip: str, secret_key: str) -> bool:
        """Verify Google reCAPTCHA token."""
        import httpx
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://www.google.com/recaptcha/api/siteverify",
                    data={
                        "secret": secret_key,
                        "response": token,
                        "remoteip": remote_ip,
                    },
                )
                result = response.json()
                return result.get("success", False)
        except Exception as e:
            logger.error("reCAPTCHA verification failed", error=str(e))
            return False
    
    async def _verify_hcaptcha(self, token: str, remote_ip: str, secret_key: str) -> bool:
        """Verify hCaptcha token."""
        import httpx
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://hcaptcha.com/siteverify",
                    data={
                        "secret": secret_key,
                        "response": token,
                        "remoteip": remote_ip,
                    },
                )
                result = response.json()
                return result.get("success", False)
        except Exception as e:
            logger.error("hCaptcha verification failed", error=str(e))
            return False
    
    async def _verify_turnstile(self, token: str, remote_ip: str, secret_key: str) -> bool:
        """Verify Cloudflare Turnstile token."""
        import httpx
        
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    "https://challenges.cloudflare.com/turnstile/v0/siteverify",
                    json={
                        "secret": secret_key,
                        "response": token,
                        "remoteip": remote_ip,
                    },
                )
                result = response.json()
                return result.get("success", False)
        except Exception as e:
            logger.error("Turnstile verification failed", error=str(e))
            return False
    
    def get_captcha_site_key(self) -> Optional[str]:
        """Get CAPTCHA site key for frontend."""
        if self._captcha_config["enabled"]:
            return self._captcha_config["site_key"]
        return None


# Global instance
bot_detector = BotDetector()
