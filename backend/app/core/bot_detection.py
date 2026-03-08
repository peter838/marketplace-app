"""
Advanced Bot Detection Engine
Distinguishes between legitimate users, good bots, and malicious bots
"""
import re
import json
import hashlib
import ipaddress
from typing import Optional, Dict, List, Set, Tuple
from dataclasses import dataclass, field
from enum import Enum
from datetime import datetime, timedelta
from collections import defaultdict
import random
import string

from fastapi import Request, HTTPException, status, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.logging import get_logger

logger = get_logger(__name__)


class BotClassification(Enum):
    """Bot classification categories"""
    HUMAN = "human"
    GOOD_BOT = "good_bot"  # Search engines, monitoring
    SUSPICIOUS = "suspicious"  # Unverified bot
    BAD_BOT = "bad_bot"  # Known malicious
    UNKNOWN = "unknown"


class ChallengeType(Enum):
    """Types of challenges"""
    NONE = "none"
    JS_CHALLENGE = "js_challenge"
    CAPTCHA = "captcha"
    PROOF_OF_WORK = "proof_of_work"
    RATE_LIMIT = "rate_limit"


@dataclass
class BotProfile:
    """Profile of a detected bot/user"""
    ip: str
    user_agent: str
    fingerprint: str
    classification: BotClassification
    confidence: float  # 0.0 to 1.0
    first_seen: datetime = field(default_factory=datetime.utcnow)
    last_seen: datetime = field(default_factory=datetime.utcnow)
    request_count: int = 0
    challenge_solved: bool = False
    challenge_type: ChallengeType = ChallengeType.NONE
    behavior_score: float = 0.0
    headers_consistency: float = 1.0


class BotDetectionEngine:
    """
    Multi-factor bot detection with challenge-response
    
    Detection Methods:
    - Known bot signatures (search engines, etc.)
    - Browser fingerprinting consistency
    - Behavioral analysis patterns
    - Request rate analysis
    - Header consistency checks
    - JavaScript challenge capability
    """
    
    # Known good bot patterns
    GOOD_BOTS = {
        "googlebot": r"Googlebot",
        "bingbot": r"Bingbot",
        "slurp": r"Yahoo! Slurp",
        "duckduckbot": r"DuckDuckBot",
        "baiduspider": r"Baiduspider",
        "yandexbot": r"YandexBot",
        "facebookexternalhit": r"facebookexternalhit",
        "twitterbot": r"Twitterbot",
        "linkedinbot": r"LinkedInBot",
        "slackbot": r"Slackbot",
        "applebot": r"Applebot",
        "semrush": r"SemrushBot",
        "ahrefs": r"AhrefsBot",
        "moz": r"rogerbot",
        "uptimerobot": r"UptimeRobot",
        "pingdom": r"Pingdom",
        "datadog": r"Datadog",
        "newrelic": r"NewRelic",
    }
    
    # Known bad bot patterns
    BAD_BOTS = {
        "scrapy": r"Scrapy",
        "curl": r"^curl",
        "wget": r"^Wget",
        "python_requests": r"^python-requests",
        "java": r"^Java/",
        "scrapinghub": r"ScrapingHub",
        "phantomjs": r"PhantomJS",
        "selenium": r"Selenium",
        "headless": r"HeadlessChrome",
        " puppeteer": r"Puppeteer",
        "mechanize": r"Mechanize",
        "urllib": r"urllib",
        "httpclient": r"HTTPClient",
    }
    
    # Browser indicators (legitimate browsers should have these)
    BROWSER_INDICATORS = [
        "Mozilla/5.0",
        "AppleWebKit/",
        "Chrome/",
        "Firefox/",
        "Safari/",
        "Edge/",
        "Opera/",
    ]
    
    # Required headers for legitimate browsers
    EXPECTED_HEADERS = [
        "accept",
        "accept-language",
        "accept-encoding",
    ]
    
    def __init__(self):
        self.profiles: Dict[str, BotProfile] = {}
        self.request_times: Dict[str, List[datetime]] = defaultdict(list)
        self.challenge_tokens: Dict[str, Tuple[str, datetime]] = {}
        self.blocked_ips: Set[str] = set()
        self._compile_patterns()
        
    def _compile_patterns(self):
        """Compile bot detection patterns"""
        self.good_bot_patterns = {
            name: re.compile(pattern, re.IGNORECASE)
            for name, pattern in self.GOOD_BOTS.items()
        }
        self.bad_bot_patterns = {
            name: re.compile(pattern, re.IGNORECASE)
            for name, pattern in self.BAD_BOTS.items()
        }
    
    def analyze_request(self, request: Request) -> BotProfile:
        """
        Analyze request and return bot profile
        """
        client_ip = self._get_client_ip(request)
        user_agent = request.headers.get("user-agent", "")
        fingerprint = self._generate_fingerprint(request)
        
        # Check cache
        if fingerprint in self.profiles:
            profile = self.profiles[fingerprint]
            profile.last_seen = datetime.utcnow()
            profile.request_count += 1
            return profile
        
        # Create new profile
        profile = self._create_profile(client_ip, user_agent, fingerprint, request)
        self.profiles[fingerprint] = profile
        
        # Clean old profiles periodically
        if len(self.profiles) > 10000:
            self._cleanup_old_profiles()
        
        return profile
    
    def _create_profile(
        self, ip: str, user_agent: str, fingerprint: str, request: Request
    ) -> BotProfile:
        """Create a new bot profile"""
        
        # Check for known bot signatures
        good_bot = self._detect_good_bot(user_agent)
        if good_bot:
            return BotProfile(
                ip=ip,
                user_agent=user_agent,
                fingerprint=fingerprint,
                classification=BotClassification.GOOD_BOT,
                confidence=0.95,
                challenge_solved=True
            )
        
        bad_bot = self._detect_bad_bot(user_agent)
        if bad_bot:
            self.blocked_ips.add(ip)
            return BotProfile(
                ip=ip,
                user_agent=user_agent,
                fingerprint=fingerprint,
                classification=BotClassification.BAD_BOT,
                confidence=0.95,
                behavior_score=-100
            )
        
        # Analyze browser characteristics
        browser_score = self._analyze_browser_characteristics(request)
        behavior_score = self._analyze_behavior(ip)
        header_score = self._analyze_headers(request)
        
        # Calculate overall score
        total_score = browser_score * 0.4 + behavior_score * 0.4 + header_score * 0.2
        
        # Classify based on score
        if total_score >= 0.8:
            classification = BotClassification.HUMAN
            confidence = total_score
        elif total_score >= 0.5:
            classification = BotClassification.SUSPICIOUS
            confidence = 0.6
        else:
            classification = BotClassification.UNKNOWN
            confidence = 0.4
        
        return BotProfile(
            ip=ip,
            user_agent=user_agent,
            fingerprint=fingerprint,
            classification=classification,
            confidence=confidence,
            behavior_score=total_score,
            headers_consistency=header_score
        )
    
    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"
    
    def _generate_fingerprint(self, request: Request) -> str:
        """Generate unique fingerprint for request"""
        components = [
            self._get_client_ip(request),
            request.headers.get("user-agent", ""),
            request.headers.get("accept-language", ""),
            request.headers.get("accept-encoding", ""),
        ]
        fingerprint_str = "|".join(components)
        return hashlib.sha256(fingerprint_str.encode()).hexdigest()[:32]
    
    def _detect_good_bot(self, user_agent: str) -> Optional[str]:
        """Detect if request is from a known good bot"""
        for name, pattern in self.good_bot_patterns.items():
            if pattern.search(user_agent):
                return name
        return None
    
    def _detect_bad_bot(self, user_agent: str) -> Optional[str]:
        """Detect if request is from a known bad bot"""
        for name, pattern in self.bad_bot_patterns.items():
            if pattern.search(user_agent):
                return name
        return None
    
    def _analyze_browser_characteristics(self, request: Request) -> float:
        """Analyze browser characteristics (0.0 to 1.0)"""
        user_agent = request.headers.get("user-agent", "")
        score = 0.0
        
        # Check for browser indicators
        for indicator in self.BROWSER_INDICATORS:
            if indicator in user_agent:
                score += 0.15
        
        # Cap at 0.75 for browser indicators alone
        score = min(score, 0.75)
        
        # Check for suspicious patterns
        suspicious_patterns = [
            r"^[0-9]+$",  # Numeric only
            r"^\s*$",  # Empty or whitespace
            r"Mozilla/5\.0\s*$",  # Incomplete Mozilla string
        ]
        for pattern in suspicious_patterns:
            if re.search(pattern, user_agent):
                score -= 0.3
        
        return max(0.0, min(1.0, score))
    
    def _analyze_behavior(self, ip: str) -> float:
        """Analyze request behavior patterns"""
        now = datetime.utcnow()
        
        # Record request time
        self.request_times[ip].append(now)
        
        # Clean old entries (older than 1 hour)
        cutoff = now - timedelta(hours=1)
        self.request_times[ip] = [
            t for t in self.request_times[ip] if t > cutoff
        ]
        
        recent_requests = len(self.request_times[ip])
        
        # Calculate requests per minute
        minute_ago = now - timedelta(minutes=1)
        requests_per_minute = len([
            t for t in self.request_times[ip] if t > minute_ago
        ])
        
        # Score based on rate
        if requests_per_minute > 100:
            return 0.0  # Too fast, likely bot
        elif requests_per_minute > 50:
            return 0.3
        elif requests_per_minute > 20:
            return 0.6
        elif requests_per_minute > 5:
            return 0.8
        else:
            return 1.0  # Normal human rate
    
    def _analyze_headers(self, request: Request) -> float:
        """Analyze header consistency"""
        score = 1.0
        
        # Check for expected headers
        for header in self.EXPECTED_HEADERS:
            if not request.headers.get(header):
                score -= 0.2
        
        # Check for suspicious headers
        suspicious_headers = [
            "x-scrapy",
            "x-crawler",
            "x-bot",
        ]
        for header in suspicious_headers:
            if request.headers.get(header):
                score -= 0.5
        
        return max(0.0, score)
    
    def generate_challenge(self, profile: BotProfile) -> Tuple[ChallengeType, Dict]:
        """Generate appropriate challenge for suspicious traffic"""
        
        if profile.classification == BotClassification.HUMAN:
            return ChallengeType.NONE, {}
        
        if profile.classification == BotClassification.GOOD_BOT:
            return ChallengeType.NONE, {}
        
        if profile.classification == BotClassification.BAD_BOT:
            return ChallengeType.RATE_LIMIT, {"retry_after": 3600}
        
        # For suspicious/unknown, use progressive challenges
        if profile.behavior_score < 0.3:
            # Proof of work for very suspicious
            challenge = self._generate_proof_of_work()
            profile.challenge_type = ChallengeType.PROOF_OF_WORK
            return ChallengeType.PROOF_OF_WORK, challenge
        elif profile.behavior_score < 0.5:
            # JavaScript challenge
            challenge = self._generate_js_challenge(profile.fingerprint)
            profile.challenge_type = ChallengeType.JS_CHALLENGE
            return ChallengeType.JS_CHALLENGE, challenge
        else:
            # Rate limiting for mildly suspicious
            return ChallengeType.RATE_LIMIT, {"retry_after": 60}
    
    def _generate_js_challenge(self, fingerprint: str) -> Dict:
        """Generate JavaScript challenge"""
        token = ''.join(random.choices(string.ascii_letters + string.digits, k=32))
        expiry = datetime.utcnow() + timedelta(minutes=5)
        self.challenge_tokens[fingerprint] = (token, expiry)
        
        # Simple math challenge that requires JS execution
        a = random.randint(10, 99)
        b = random.randint(10, 99)
        expected = a + b
        
        return {
            "challenge_id": fingerprint,
            "script": f"""
                (function() {{
                    var result = {a} + {b};
                    document.cookie = 'bot_challenge_' + '{fingerprint[:8]}' + '=' + result + '; path=/';
                    return result;
                }})();
            """,
            "expected_result": str(expected),
            "expires_in": 300
        }
    
    def _generate_proof_of_work(self) -> Dict:
        """Generate proof-of-work challenge"""
        difficulty = 4
        prefix = ''.join(random.choices(string.ascii_letters + string.digits, k=16))
        
        return {
            "challenge": prefix,
            "difficulty": difficulty,
            "algorithm": "sha256",
            "instruction": f"Find nonce such that SHA256('{prefix}' + nonce) starts with {difficulty} zeros"
        }
    
    def verify_challenge(self, fingerprint: str, response: str) -> bool:
        """Verify challenge response"""
        if fingerprint not in self.challenge_tokens:
            return False
        
        expected_token, expiry = self.challenge_tokens[fingerprint]
        
        if datetime.utcnow() > expiry:
            del self.challenge_tokens[fingerprint]
            return False
        
        if response == expected_token:
            if fingerprint in self.profiles:
                self.profiles[fingerprint].challenge_solved = True
                self.profiles[fingerprint].classification = BotClassification.HUMAN
                self.profiles[fingerprint].confidence = 0.85
            del self.challenge_tokens[fingerprint]
            return True
        
        return False
    
    def _cleanup_old_profiles(self):
        """Remove old profiles to prevent memory bloat"""
        cutoff = datetime.utcnow() - timedelta(hours=24)
        self.profiles = {
            k: v for k, v in self.profiles.items()
            if v.last_seen > cutoff
        }
    
    def get_stats(self) -> Dict:
        """Get bot detection statistics"""
        classifications = defaultdict(int)
        for profile in self.profiles.values():
            classifications[profile.classification.value] += 1
        
        return {
            "total_profiles": len(self.profiles),
            "blocked_ips": len(self.blocked_ips),
            "active_challenges": len(self.challenge_tokens),
            "classifications": dict(classifications),
            "good_bot_signatures": len(self.GOOD_BOTS),
            "bad_bot_signatures": len(self.BAD_BOTS),
        }


class BotDetectionMiddleware(BaseHTTPMiddleware):
    """Middleware for bot detection"""
    
    def __init__(self, app, engine: Optional[BotDetectionEngine] = None):
        super().__init__(app)
        self.engine = engine or BotDetectionEngine()
    
    async def dispatch(self, request: Request, call_next):
        """Process request through bot detection"""
        # Skip health checks and API endpoints
        if request.url.path.startswith(("/health", "/live", "/ready", "/api/v")):
            return await call_next(request)
        
        profile = self.engine.analyze_request(request)
        
        # Attach profile to request state
        request.state.bot_profile = profile
        
        # Block bad bots immediately
        if profile.classification == BotClassification.BAD_BOT:
            logger.warning(f"Blocked bad bot: {profile.user_agent[:50]}")
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Access denied"
            )
        
        # Issue challenge for suspicious traffic on HTML pages
        if (profile.classification == BotClassification.SUSPICIOUS and
            "text/html" in request.headers.get("accept", "")):
            challenge_type, challenge_data = self.engine.generate_challenge(profile)
            
            if challenge_type == ChallengeType.RATE_LIMIT:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    headers={"Retry-After": str(challenge_data.get("retry_after", 60))},
                    detail="Rate limit exceeded"
                )
        
        return await call_next(request)


# Global engine instance
_bot_engine: Optional[BotDetectionEngine] = None


def get_bot_engine() -> BotDetectionEngine:
    """Get or create global bot detection engine"""
    global _bot_engine
    if _bot_engine is None:
        _bot_engine = BotDetectionEngine()
    return _bot_engine
