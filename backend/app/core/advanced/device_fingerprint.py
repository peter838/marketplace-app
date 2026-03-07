"""
Device Fingerprinting for Enhanced Authentication

Provides device identification and anomaly detection for security purposes.
"""
import hashlib
import json
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import Any, Dict, List, Optional, Set
from enum import Enum

from app.core.logging import get_logger

logger = get_logger(__name__)


class FingerprintRiskLevel(str, Enum):
    """Risk level for fingerprint anomalies."""
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class DeviceFingerprint:
    """Represents a device fingerprint."""
    fingerprint_id: str
    user_id: Optional[str]
    
    # Browser/Client characteristics
    user_agent: str
    accept_language: str
    screen_resolution: Optional[str]
    color_depth: Optional[int]
    timezone: Optional[str]
    
    # Network characteristics
    ip_address: Optional[str]
    
    # Hashed identifiers (privacy-preserving)
    canvas_hash: Optional[str]  # Canvas fingerprinting hash
    webgl_hash: Optional[str]   # WebGL fingerprinting hash
    fonts_hash: Optional[str]   # Installed fonts hash
    
    # Metadata
    created_at: datetime
    last_seen_at: datetime
    seen_count: int = 1
    is_trusted: bool = False
    is_blocked: bool = False
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        return {
            "fingerprint_id": self.fingerprint_id,
            "user_id": self.user_id,
            "user_agent": self.user_agent,
            "accept_language": self.accept_language,
            "screen_resolution": self.screen_resolution,
            "color_depth": self.color_depth,
            "timezone": self.timezone,
            "ip_address": self.ip_address,
            "created_at": self.created_at.isoformat(),
            "last_seen_at": self.last_seen_at.isoformat(),
            "seen_count": self.seen_count,
            "is_trusted": self.is_trusted,
            "is_blocked": self.is_blocked,
        }


@dataclass
class FingerprintComparison:
    """Result of comparing two fingerprints."""
    match_score: float  # 0.0 to 1.0
    risk_level: FingerprintRiskLevel
    differences: List[str]
    recommendations: List[str]


class FingerprintManager:
    """
    Manages device fingerprints for authentication enhancement.
    
    Features:
    - Device identification without cookies
    - Anomaly detection for suspicious logins
    - Trust scoring for devices
    - Privacy-preserving fingerprinting
    """
    
    # Weights for fingerprint matching
    WEIGHTS = {
        "user_agent": 0.25,
        "accept_language": 0.10,
        "screen_resolution": 0.15,
        "color_depth": 0.05,
        "timezone": 0.10,
        "ip_address": 0.20,
        "canvas_hash": 0.10,
        "webgl_hash": 0.05,
    }
    
    # Risk thresholds
    RISK_THRESHOLDS = {
        FingerprintRiskLevel.LOW: 0.85,
        FingerprintRiskLevel.MEDIUM: 0.70,
        FingerprintRiskLevel.HIGH: 0.50,
        FingerprintRiskLevel.CRITICAL: 0.0,
    }
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._fingerprints: Dict[str, DeviceFingerprint] = {}
        self._user_fingerprints: Dict[str, Set[str]] = {}  # user_id -> set of fingerprint_ids
    
    def generate_fingerprint(
        self,
        user_agent: str,
        accept_language: str = "",
        screen_resolution: Optional[str] = None,
        color_depth: Optional[int] = None,
        timezone: Optional[str] = None,
        ip_address: Optional[str] = None,
        canvas_hash: Optional[str] = None,
        webgl_hash: Optional[str] = None,
        fonts_hash: Optional[str] = None,
        user_id: Optional[str] = None,
    ) -> DeviceFingerprint:
        """
        Generate a device fingerprint from client characteristics.
        
        The fingerprint is deterministic - same device characteristics
        will always produce the same fingerprint_id.
        """
        # Create deterministic fingerprint ID
        fingerprint_data = {
            "user_agent": user_agent,
            "accept_language": accept_language,
            "screen_resolution": screen_resolution,
            "color_depth": color_depth,
            "timezone": timezone,
            "canvas_hash": canvas_hash,
            "webgl_hash": webgl_hash,
            "fonts_hash": fonts_hash,
        }
        
        # Remove None values and sort for consistency
        fingerprint_data = {k: v for k, v in sorted(fingerprint_data.items()) if v is not None}
        data_str = json.dumps(fingerprint_data, sort_keys=True)
        fingerprint_id = hashlib.sha256(data_str.encode()).hexdigest()[:32]
        
        now = datetime.utcnow()
        
        # Check if fingerprint exists
        existing = self._get_fingerprint(fingerprint_id)
        if existing:
            existing.last_seen_at = now
            existing.seen_count += 1
            if user_id and not existing.user_id:
                existing.user_id = user_id
                self._associate_with_user(user_id, fingerprint_id)
            self._store_fingerprint(existing)
            logger.debug("Existing fingerprint updated", fingerprint_id=fingerprint_id)
            return existing
        
        # Create new fingerprint
        fingerprint = DeviceFingerprint(
            fingerprint_id=fingerprint_id,
            user_id=user_id,
            user_agent=user_agent[:500],  # Limit length
            accept_language=accept_language[:100],
            screen_resolution=screen_resolution,
            color_depth=color_depth,
            timezone=timezone,
            ip_address=ip_address,
            canvas_hash=canvas_hash,
            webgl_hash=webgl_hash,
            fonts_hash=fonts_hash,
            created_at=now,
            last_seen_at=now,
        )
        
        self._store_fingerprint(fingerprint)
        
        if user_id:
            self._associate_with_user(user_id, fingerprint_id)
        
        logger.info("New device fingerprint created", fingerprint_id=fingerprint_id, user_id=user_id)
        return fingerprint
    
    def verify_fingerprint(
        self,
        fingerprint_id: str,
        user_id: str,
        current_fingerprint: DeviceFingerprint,
    ) -> FingerprintComparison:
        """
        Verify a fingerprint against known fingerprints for a user.
        
        Returns comparison result with risk assessment.
        """
        # Get user's known fingerprints
        known_ids = self._user_fingerprints.get(user_id, set())
        
        if not known_ids:
            # First time user - no history to compare
            return FingerprintComparison(
                match_score=0.5,
                risk_level=FingerprintRiskLevel.MEDIUM,
                differences=["first_time_device"],
                recommendations=["require_additional_verification"],
            )
        
        if fingerprint_id in known_ids:
            # Known device
            stored = self._get_fingerprint(fingerprint_id)
            if stored and stored.is_trusted:
                return FingerprintComparison(
                    match_score=1.0,
                    risk_level=FingerprintRiskLevel.LOW,
                    differences=[],
                    recommendations=[],
                )
            else:
                return FingerprintComparison(
                    match_score=0.9,
                    risk_level=FingerprintRiskLevel.LOW,
                    differences=["known_but_not_trusted"],
                    recommendations=["prompt_for_trust"],
                )
        
        # Unknown device - compare characteristics
        best_match = None
        best_score = 0.0
        
        for known_id in known_ids:
            known_fp = self._get_fingerprint(known_id)
            if known_fp:
                score = self._calculate_similarity(current_fingerprint, known_fp)
                if score > best_score:
                    best_score = score
                    best_match = known_fp
        
        # Determine risk level
        differences = self._find_differences(current_fingerprint, best_match) if best_match else ["completely_new_device"]
        risk_level = self._determine_risk_level(best_score, differences)
        
        recommendations = self._generate_recommendations(risk_level, differences)
        
        logger.info(
            "Fingerprint verification",
            fingerprint_id=fingerprint_id,
            user_id=user_id,
            match_score=best_score,
            risk_level=risk_level.value,
        )
        
        return FingerprintComparison(
            match_score=best_score,
            risk_level=risk_level,
            differences=differences,
            recommendations=recommendations,
        )
    
    def trust_fingerprint(self, fingerprint_id: str, user_id: str) -> bool:
        """Mark a fingerprint as trusted for a user."""
        fingerprint = self._get_fingerprint(fingerprint_id)
        if not fingerprint:
            return False
        
        if fingerprint.user_id != user_id:
            logger.warning(
                "Attempt to trust fingerprint belonging to different user",
                fingerprint_id=fingerprint_id,
                fingerprint_user=fingerprint.user_id,
                requesting_user=user_id,
            )
            return False
        
        fingerprint.is_trusted = True
        self._store_fingerprint(fingerprint)
        
        logger.info("Fingerprint marked as trusted", fingerprint_id=fingerprint_id, user_id=user_id)
        return True
    
    def block_fingerprint(self, fingerprint_id: str, reason: str = "") -> bool:
        """Block a fingerprint from being used."""
        fingerprint = self._get_fingerprint(fingerprint_id)
        if not fingerprint:
            return False
        
        fingerprint.is_blocked = True
        fingerprint.metadata = getattr(fingerprint, 'metadata', {})
        fingerprint.metadata["block_reason"] = reason
        fingerprint.metadata["blocked_at"] = datetime.utcnow().isoformat()
        
        self._store_fingerprint(fingerprint)
        
        logger.warning("Fingerprint blocked", fingerprint_id=fingerprint_id, reason=reason)
        return True
    
    def get_user_devices(self, user_id: str) -> List[DeviceFingerprint]:
        """Get all known devices for a user."""
        fingerprint_ids = self._user_fingerprints.get(user_id, set())
        devices = []
        
        for fp_id in fingerprint_ids:
            fp = self._get_fingerprint(fp_id)
            if fp:
                devices.append(fp)
        
        # Sort by last seen
        devices.sort(key=lambda d: d.last_seen_at, reverse=True)
        return devices
    
    def _calculate_similarity(
        self,
        fp1: DeviceFingerprint,
        fp2: DeviceFingerprint,
    ) -> float:
        """Calculate similarity score between two fingerprints."""
        scores = []
        weights = []
        
        comparisons = [
            ("user_agent", fp1.user_agent, fp2.user_agent),
            ("accept_language", fp1.accept_language, fp2.accept_language),
            ("screen_resolution", fp1.screen_resolution, fp2.screen_resolution),
            ("color_depth", fp1.color_depth, fp2.color_depth),
            ("timezone", fp1.timezone, fp2.timezone),
            ("ip_address", fp1.ip_address, fp2.ip_address),
            ("canvas_hash", fp1.canvas_hash, fp2.canvas_hash),
            ("webgl_hash", fp1.webgl_hash, fp2.webgl_hash),
        ]
        
        for field, val1, val2 in comparisons:
            if val1 is not None and val2 is not None:
                weight = self.WEIGHTS.get(field, 0.1)
                weights.append(weight)
                
                if val1 == val2:
                    scores.append(weight)
                else:
                    # Partial match for user agent (same browser)
                    if field == "user_agent":
                        # Check if same browser family
                        if self._same_browser_family(val1, val2):
                            scores.append(weight * 0.5)
                        else:
                            scores.append(0)
                    else:
                        scores.append(0)
        
        if not weights:
            return 0.0
        
        return sum(scores) / sum(weights)
    
    def _same_browser_family(self, ua1: str, ua2: str) -> bool:
        """Check if two user agents are from the same browser family."""
        # Simple check - could be enhanced with proper UA parsing
        browsers = ["Chrome", "Firefox", "Safari", "Edge", "Opera"]
        ua1_lower = ua1.lower()
        ua2_lower = ua2.lower()
        
        for browser in browsers:
            if browser.lower() in ua1_lower and browser.lower() in ua2_lower:
                return True
        return False
    
    def _find_differences(
        self,
        current: DeviceFingerprint,
        known: Optional[DeviceFingerprint],
    ) -> List[str]:
        """Find differences between fingerprints."""
        if not known:
            return ["no_known_device"]
        
        differences = []
        
        if current.user_agent != known.user_agent:
            differences.append("user_agent_changed")
        
        if current.ip_address != known.ip_address:
            differences.append("ip_address_changed")
        
        if current.timezone != known.timezone:
            differences.append("timezone_changed")
        
        if current.screen_resolution != known.screen_resolution:
            differences.append("screen_resolution_changed")
        
        return differences
    
    def _determine_risk_level(self, match_score: float, differences: List[str]) -> FingerprintRiskLevel:
        """Determine risk level based on match score and differences."""
        # High risk indicators
        if "timezone_changed" in differences and "ip_address_changed" in differences:
            return FingerprintRiskLevel.HIGH
        
        for level, threshold in sorted(self.RISK_THRESHOLDS.items(), key=lambda x: x[1], reverse=True):
            if match_score >= threshold:
                return level
        
        return FingerprintRiskLevel.CRITICAL
    
    def _generate_recommendations(
        self,
        risk_level: FingerprintRiskLevel,
        differences: List[str],
    ) -> List[str]:
        """Generate security recommendations based on risk."""
        recommendations = []
        
        if risk_level == FingerprintRiskLevel.CRITICAL:
            recommendations.extend([
                "require_mfa",
                "send_security_alert",
                "review_recent_activity",
            ])
        elif risk_level == FingerprintRiskLevel.HIGH:
            recommendations.extend([
                "require_mfa",
                "send_email_notification",
            ])
        elif risk_level == FingerprintRiskLevel.MEDIUM:
            recommendations.append("prompt_for_device_recognition")
        
        if "ip_address_changed" in differences:
            recommendations.append("verify_location")
        
        return recommendations
    
    def _store_fingerprint(self, fingerprint: DeviceFingerprint) -> None:
        """Store fingerprint in backend."""
        self._fingerprints[fingerprint.fingerprint_id] = fingerprint
        if self._storage:
            self._storage.store_fingerprint(fingerprint)
    
    def _get_fingerprint(self, fingerprint_id: str) -> Optional[DeviceFingerprint]:
        """Retrieve fingerprint from backend."""
        if fingerprint_id in self._fingerprints:
            return self._fingerprints[fingerprint_id]
        if self._storage:
            return self._storage.get_fingerprint(fingerprint_id)
        return None
    
    def _associate_with_user(self, user_id: str, fingerprint_id: str) -> None:
        """Associate a fingerprint with a user."""
        if user_id not in self._user_fingerprints:
            self._user_fingerprints[user_id] = set()
        self._user_fingerprints[user_id].add(fingerprint_id)


# Global instance
fingerprint_manager = FingerprintManager()
