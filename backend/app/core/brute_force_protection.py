"""
Brute Force Protection and Account Lockout System

Prevents brute force attacks by tracking failed attempts and temporarily locking accounts.
"""
import time
from datetime import datetime, timedelta
from typing import Dict, Optional, List
from dataclasses import dataclass, field
from enum import Enum
import hashlib

from app.core.config import settings
from app.core.cache import get_cache
from app.core.logging import get_logger

logger = get_logger(__name__)


class LockoutReason(str, Enum):
    """Reason for account lockout."""
    FAILED_LOGIN = "failed_login"
    SUSPICIOUS_ACTIVITY = "suspicious_activity"
    RATE_LIMIT_EXCEEDED = "rate_limit_exceeded"
    ADMIN_ACTION = "admin_action"


@dataclass
class FailedAttempt:
    """Record of a failed authentication attempt."""
    timestamp: float
    ip_address: str
    username: str
    reason: str


@dataclass  
class LockoutRecord:
    """Account lockout record."""
    identifier: str  # username or IP
    locked_at: datetime
    expires_at: datetime
    reason: LockoutReason
    attempt_count: int
    ip_addresses: List[str] = field(default_factory=list)
    
    def to_dict(self) -> Dict:
        return {
            "identifier": self.identifier,
            "locked_at": self.locked_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "reason": self.reason.value,
            "attempt_count": self.attempt_count,
            "ip_addresses": self.ip_addresses,
        }


class BruteForceProtector:
    """
    Protects against brute force attacks through rate limiting and account lockout.
    
    Features:
    - Track failed login attempts per username and IP
    - Progressive lockout durations (exponential backoff)
    - IP-based and username-based protection
    - Whitelist support for trusted IPs
    - Audit logging of all security events
    """
    
    # Configuration
    MAX_ATTEMPTS = 5  # Failed attempts before lockout
    BASE_LOCKOUT_SECONDS = 300  # 5 minutes base lockout
    MAX_LOCKOUT_SECONDS = 86400  # 24 hours max lockout
    ATTEMPT_WINDOW_SECONDS = 900  # 15 minutes window for counting attempts
    
    def __init__(self):
        """Initialize the brute force protector."""
        self._cache = None
        self._whitelist: set = set()
    
    def _get_cache(self):
        """Get cache backend."""
        if self._cache is None:
            self._cache = get_cache()
        return self._cache
    
    def is_whitelisted(self, ip_address: str) -> bool:
        """Check if IP is whitelisted."""
        return ip_address in self._whitelist
    
    def add_to_whitelist(self, ip_address: str) -> None:
        """Add IP to whitelist."""
        self._whitelist.add(ip_address)
        logger.info("IP added to whitelist", ip=ip_address)
    
    def remove_from_whitelist(self, ip_address: str) -> None:
        """Remove IP from whitelist."""
        self._whitelist.discard(ip_address)
        logger.info("IP removed from whitelist", ip=ip_address)
    
    def record_failed_attempt(
        self,
        username: str,
        ip_address: str,
        reason: str = "Invalid credentials"
    ) -> bool:
        """
        Record a failed authentication attempt.
        
        Returns:
            True if account is now locked, False otherwise
        """
        if self.is_whitelisted(ip_address):
            logger.debug("Failed attempt from whitelisted IP", ip=ip_address)
            return False
        
        cache = self._get_cache()
        now = time.time()
        
        # Create attempt record
        attempt = FailedAttempt(
            timestamp=now,
            ip_address=ip_address,
            username=username,
            reason=reason,
        )
        
        # Track by username
        username_key = f"failed_attempts:user:{username}"
        user_attempts = self._get_attempts(username_key)
        user_attempts.append(attempt)
        user_attempts = self._clean_old_attempts(user_attempts)
        self._store_attempts(username_key, user_attempts)
        
        # Track by IP
        ip_key = f"failed_attempts:ip:{ip_address}"
        ip_attempts = self._get_attempts(ip_key)
        ip_attempts.append(attempt)
        ip_attempts = self._clean_old_attempts(ip_attempts)
        self._store_attempts(ip_key, ip_attempts)
        
        logger.warning(
            "Failed authentication attempt recorded",
            username=username,
            ip=ip_address,
            reason=reason,
            user_attempt_count=len(user_attempts),
            ip_attempt_count=len(ip_attempts),
        )
        
        # Check if should lock
        should_lock = len(user_attempts) >= self.MAX_ATTEMPTS
        
        if should_lock:
            self._lock_account(username, ip_address, len(user_attempts))
            return True
        
        return False
    
    def is_locked(self, identifier: str) -> Optional[LockoutRecord]:
        """
        Check if an account or IP is locked.
        
        Args:
            identifier: Username or IP address
            
        Returns:
            LockoutRecord if locked and not expired, None otherwise
        """
        cache = self._get_cache()
        lockout_key = f"lockout:{identifier}"
        
        lockout_data = cache.get(lockout_key)
        if not lockout_data:
            return None
        
        lockout = LockoutRecord(
            identifier=lockout_data["identifier"],
            locked_at=datetime.fromisoformat(lockout_data["locked_at"]),
            expires_at=datetime.fromisoformat(lockout_data["expires_at"]),
            reason=LockoutReason(lockout_data["reason"]),
            attempt_count=lockout_data["attempt_count"],
            ip_addresses=lockout_data.get("ip_addresses", []),
        )
        
        # Check if expired
        if datetime.utcnow() > lockout.expires_at:
            cache.delete(lockout_key)
            logger.info("Lockout expired", identifier=identifier)
            return None
        
        return lockout
    
    def unlock(self, identifier: str, reason: str = "manual") -> bool:
        """
        Manually unlock an account or IP.
        
        Returns:
            True if was locked and now unlocked, False if not locked
        """
        cache = self._get_cache()
        lockout_key = f"lockout:{identifier}"
        
        lockout_data = cache.get(lockout_key)
        if not lockout_data:
            return False
        
        cache.delete(lockout_key)
        
        # Clear failed attempts
        attempts_key = f"failed_attempts:user:{identifier}"
        cache.delete(attempts_key)
        
        logger.info(
            "Account unlocked",
            identifier=identifier,
            reason=reason,
        )
        return True
    
    def get_remaining_attempts(self, username: str) -> int:
        """Get number of remaining allowed attempts before lockout."""
        if self.is_whitelisted(username):
            return float('inf')
        
        cache = self._get_cache()
        username_key = f"failed_attempts:user:{username}"
        attempts = self._get_attempts(username_key)
        attempts = self._clean_old_attempts(attempts)
        
        remaining = max(0, self.MAX_ATTEMPTS - len(attempts))
        return remaining
    
    def get_lockout_time_remaining(self, identifier: str) -> Optional[int]:
        """
        Get seconds remaining in lockout.
        
        Returns:
            Seconds remaining, or None if not locked
        """
        lockout = self.is_locked(identifier)
        if not lockout:
            return None
        
        remaining = (lockout.expires_at - datetime.utcnow()).total_seconds()
        return max(0, int(remaining))
    
    def record_successful_login(self, username: str, ip_address: str) -> None:
        """Record a successful login (resets failed attempts)."""
        cache = self._get_cache()
        
        # Clear failed attempts for this user
        username_key = f"failed_attempts:user:{username}"
        cache.delete(username_key)
        
        logger.info(
            "Successful login recorded",
            username=username,
            ip=ip_address,
        )
    
    def _get_attempts(self, key: str) -> List[FailedAttempt]:
        """Get failed attempts from cache."""
        cache = self._get_cache()
        data = cache.get(key)
        if not data:
            return []
        
        attempts = []
        for item in data:
            attempts.append(FailedAttempt(
                timestamp=item["timestamp"],
                ip_address=item["ip_address"],
                username=item["username"],
                reason=item["reason"],
            ))
        return attempts
    
    def _store_attempts(self, key: str, attempts: List[FailedAttempt]) -> None:
        """Store failed attempts in cache."""
        cache = self._get_cache()
        data = [
            {
                "timestamp": a.timestamp,
                "ip_address": a.ip_address,
                "username": a.username,
                "reason": a.reason,
            }
            for a in attempts
        ]
        # Store with TTL of attempt window
        cache.set(key, data, ttl=self.ATTEMPT_WINDOW_SECONDS)
    
    def _clean_old_attempts(self, attempts: List[FailedAttempt]) -> List[FailedAttempt]:
        """Remove attempts outside the tracking window."""
        cutoff = time.time() - self.ATTEMPT_WINDOW_SECONDS
        return [a for a in attempts if a.timestamp > cutoff]
    
    def _lock_account(
        self,
        username: str,
        ip_address: str,
        attempt_count: int
    ) -> None:
        """Lock an account after too many failed attempts."""
        cache = self._get_cache()
        
        # Calculate lockout duration (exponential backoff)
        # 5min, 15min, 45min, 2h, 6h, 18h, 24h (max)
        multiplier = min(attempt_count - self.MAX_ATTEMPTS + 1, 7)
        lockout_seconds = min(
            self.BASE_LOCKOUT_SECONDS * (3 ** (multiplier - 1)),
            self.MAX_LOCKOUT_SECONDS
        )
        
        locked_at = datetime.utcnow()
        expires_at = locked_at + timedelta(seconds=lockout_seconds)
        
        lockout = LockoutRecord(
            identifier=username,
            locked_at=locked_at,
            expires_at=expires_at,
            reason=LockoutReason.FAILED_LOGIN,
            attempt_count=attempt_count,
            ip_addresses=[ip_address],
        )
        
        lockout_key = f"lockout:{username}"
        cache.set(lockout_key, lockout.to_dict(), ttl=lockout_seconds)
        
        logger.warning(
            "Account locked due to failed attempts",
            username=username,
            ip=ip_address,
            attempt_count=attempt_count,
            lockout_seconds=lockout_seconds,
            expires_at=expires_at.isoformat(),
        )


# Global instance
brute_force_protector = BruteForceProtector()
