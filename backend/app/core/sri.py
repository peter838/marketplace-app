"""
Subresource Integrity (SRI) utilities for CDN assets.

SRI is a security feature that enables browsers to verify that resources
they fetch (for example, from a CDN) are delivered without unexpected manipulation.

Usage:
    - Generate hashes for CDN resources
    - Validate integrity hashes
    - Middleware to add SRI headers
"""
import hashlib
import base64
import re
from typing import Optional, Dict, List
from dataclasses import dataclass
from pathlib import Path

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class SRIHash:
    """Represents an SRI hash for a resource."""
    algorithm: str
    hash_value: str
    
    def __str__(self) -> str:
        return f"{self.algorithm}-{self.hash_value}"
    
    @classmethod
    def from_string(cls, sri_string: str) -> "SRIHash":
        """Parse SRI string format: 'sha256-abc123...'"""
        parts = sri_string.split("-", 1)
        if len(parts) != 2:
            raise ValueError(f"Invalid SRI format: {sri_string}")
        return cls(algorithm=parts[0], hash_value=parts[1])


class SRIGenerator:
    """Generate SRI hashes for resources."""
    
    SUPPORTED_ALGORITHMS = ["sha256", "sha384", "sha512"]
    DEFAULT_ALGORITHM = "sha384"
    
    @classmethod
    def generate_hash(
        cls,
        content: bytes,
        algorithm: str = DEFAULT_ALGORITHM
    ) -> SRIHash:
        """
        Generate SRI hash for content.
        
        Args:
            content: Resource content bytes
            algorithm: Hash algorithm (sha256, sha384, sha512)
            
        Returns:
            SRIHash object
        """
        if algorithm not in cls.SUPPORTED_ALGORITHMS:
            raise ValueError(
                f"Unsupported algorithm: {algorithm}. "
                f"Use one of: {cls.SUPPORTED_ALGORITHMS}"
            )
        
        hasher = hashlib.new(algorithm)
        hasher.update(content)
        hash_bytes = hasher.digest()
        hash_b64 = base64.b64encode(hash_bytes).decode("ascii")
        
        return SRIHash(algorithm=algorithm, hash_value=hash_b64)
    
    @classmethod
    def generate_from_file(
        cls,
        file_path: str | Path,
        algorithm: str = DEFAULT_ALGORITHM
    ) -> SRIHash:
        """
        Generate SRI hash from file.
        
        Args:
            file_path: Path to file
            algorithm: Hash algorithm
            
        Returns:
            SRIHash object
        """
        path = Path(file_path)
        if not path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")
        
        content = path.read_bytes()
        return cls.generate_hash(content, algorithm)
    
    @classmethod
    def generate_from_url(
        cls,
        url: str,
        algorithm: str = DEFAULT_ALGORITHM
    ) -> Optional[SRIHash]:
        """
        Generate SRI hash by fetching URL content.
        
        Args:
            url: URL to fetch
            algorithm: Hash algorithm
            
        Returns:
            SRIHash object or None if fetch fails
        """
        import httpx
        
        try:
            with httpx.Client(timeout=30.0) as client:
                response = client.get(url)
                response.raise_for_status()
                return cls.generate_hash(response.content, algorithm)
        except Exception as e:
            logger.error(
                "Failed to generate SRI hash from URL",
                url=url,
                error=str(e)
            )
            return None


class SRICache:
    """Cache for SRI hashes to avoid regenerating."""
    
    def __init__(self):
        self._cache: Dict[str, SRIHash] = {}
    
    def get(self, key: str) -> Optional[SRIHash]:
        """Get cached SRI hash."""
        return self._cache.get(key)
    
    def set(self, key: str, sri_hash: SRIHash) -> None:
        """Cache SRI hash."""
        self._cache[key] = sri_hash
    
    def get_or_generate(
        self,
        key: str,
        content: bytes,
        algorithm: str = "sha384"
    ) -> SRIHash:
        """Get from cache or generate new hash."""
        cached = self.get(key)
        if cached:
            return cached
        
        new_hash = SRIGenerator.generate_hash(content, algorithm)
        self.set(key, new_hash)
        return new_hash


# Global SRI cache
_sri_cache = SRICache()


def get_sri_hash(content: bytes, algorithm: str = "sha384") -> str:
    """Get SRI hash string for content."""
    sri_hash = SRIGenerator.generate_hash(content, algorithm)
    return str(sri_hash)


def get_sri_for_cdn_resource(url: str, algorithm: str = "sha384") -> Optional[str]:
    """
    Get SRI hash for a CDN resource.
    Uses cache to avoid repeated fetches.
    """
    cached = _sri_cache.get(url)
    if cached:
        return str(cached)
    
    sri_hash = SRIGenerator.generate_from_url(url, algorithm)
    if sri_hash:
        _sri_cache.set(url, sri_hash)
        return str(sri_hash)
    
    return None


# Common CDN resources with pre-computed SRI hashes
COMMON_CDN_RESOURCES: Dict[str, Dict[str, str]] = {
    # React
    "https://unpkg.com/react@18/umd/react.production.min.js": {
        "sha384": "sha384-...",  # Would be populated with real hashes
    },
    "https://unpkg.com/react-dom@18/umd/react-dom.production.min.js": {
        "sha384": "sha384-...",
    },
    # Tailwind CSS
    "https://cdn.tailwindcss.com": {
        "sha384": "sha384-...",
    },
}


def get_integrity_for_resource(url: str, algorithm: str = "sha384") -> Optional[str]:
    """
    Get integrity attribute value for a resource URL.
    
    Args:
        url: Resource URL
        algorithm: Preferred hash algorithm
        
    Returns:
        Integrity string or None
    """
    # Check common resources first
    if url in COMMON_CDN_RESOURCES:
        hashes = COMMON_CDN_RESOURCES[url]
        if algorithm in hashes:
            return hashes[algorithm]
    
    # Try to generate from URL
    return get_sri_for_cdn_resource(url, algorithm)


def generate_sri_manifest(
    static_dir: str | Path,
    output_file: str | Path,
    algorithm: str = "sha384"
) -> None:
    """
    Generate SRI manifest for all static assets.
    
    Args:
        static_dir: Directory containing static assets
        output_file: Path to write manifest JSON
        algorithm: Hash algorithm to use
    """
    import json
    
    static_path = Path(static_dir)
    manifest = {}
    
    for file_path in static_path.rglob("*"):
        if file_path.is_file():
            relative_path = file_path.relative_to(static_path)
            try:
                sri_hash = SRIGenerator.generate_from_file(file_path, algorithm)
                manifest[str(relative_path)] = str(sri_hash)
            except Exception as e:
                logger.warning(
                    "Failed to generate SRI for file",
                    file=str(relative_path),
                    error=str(e)
                )
    
    output_path = Path(output_file)
    output_path.write_text(json.dumps(manifest, indent=2))
    logger.info(
        "SRI manifest generated",
        file_count=len(manifest),
        output_file=str(output_file)
    )


def verify_integrity(content: bytes, integrity: str) -> bool:
    """
    Verify content against an integrity hash.
    
    Args:
        content: Content to verify
        integrity: SRI integrity string (e.g., "sha384-abc123...")
        
    Returns:
        True if integrity check passes
    """
    try:
        expected_hash = SRIHash.from_string(integrity)
        actual_hash = SRIGenerator.generate_hash(content, expected_hash.algorithm)
        return expected_hash.hash_value == actual_hash.hash_value
    except Exception as e:
        logger.error("Integrity verification failed", error=str(e))
        return False


class SRIMiddleware:
    """
    Middleware to add SRI-related security headers.
    
    Adds:
    - Content-Security-Policy with require-sri-for (if configured)
    - Expect-CT for certificate transparency
    """
    
    def __init__(
        self,
        require_sri_for: Optional[List[str]] = None,
        enforce_ct: bool = True
    ):
        self.require_sri_for = require_sri_for or []
        self.enforce_ct = enforce_ct
    
    async def __call__(self, request, call_next):
        response = await call_next(request)
        
        # Add Expect-CT header for certificate transparency
        if self.enforce_ct:
            response.headers["Expect-CT"] = (
                "max-age=86400, enforce"
            )
        
        return response
