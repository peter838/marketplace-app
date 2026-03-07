"""
Cache Invalidation System

Provides intelligent cache invalidation with:
- Pattern-based invalidation
- Tag-based invalidation
- Cascade invalidation
- Delayed invalidation
- Invalidation queues
"""
import asyncio
import fnmatch
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Callable
from collections import defaultdict

from app.core.logging import get_logger

logger = get_logger(__name__)


class InvalidationPattern(str, Enum):
    """Types of invalidation patterns."""
    EXACT = "exact"
    PREFIX = "prefix"
    SUFFIX = "suffix"
    GLOB = "glob"
    REGEX = "regex"
    TAG = "tag"


class InvalidationPriority(str, Enum):
    """Priority levels for invalidation."""
    CRITICAL = "critical"  # Immediate
    HIGH = "high"          # Within 1 second
    NORMAL = "normal"      # Within 5 seconds
    LOW = "low"            # Within 30 seconds


@dataclass
class CacheInvalidation:
    """A cache invalidation request."""
    invalidation_id: str
    pattern: str
    pattern_type: InvalidationPattern
    priority: InvalidationPriority
    created_at: datetime
    executed_at: Optional[datetime] = None
    affected_keys: List[str] = field(default_factory=list)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "invalidation_id": self.invalidation_id,
            "pattern": self.pattern,
            "pattern_type": self.pattern_type.value,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat(),
            "executed_at": self.executed_at.isoformat() if self.executed_at else None,
            "affected_keys_count": len(self.affected_keys),
        }


@dataclass
class CacheTag:
    """A cache tag for grouped invalidation."""
    tag_name: str
    keys: Set[str] = field(default_factory=set)
    created_at: datetime = field(default_factory=datetime.utcnow)
    last_accessed: datetime = field(default_factory=datetime.utcnow)
    
    def add_key(self, key: str) -> None:
        """Add a key to this tag."""
        self.keys.add(key)
        self.last_accessed = datetime.utcnow()
    
    def remove_key(self, key: str) -> None:
        """Remove a key from this tag."""
        self.keys.discard(key)
        self.last_accessed = datetime.utcnow()


class CacheInvalidator:
    """
    Intelligent cache invalidation system.
    
    Features:
    - Pattern-based invalidation (exact, prefix, suffix, glob, regex)
    - Tag-based invalidation
    - Cascade invalidation (invalidate related keys)
    - Delayed/batch invalidation
    - Invalidation queue with priorities
    - Statistics and monitoring
    """
    
    def __init__(self, cache_backend=None):
        self._cache = cache_backend
        self._tags: Dict[str, CacheTag] = {}
        self._key_tags: Dict[str, Set[str]] = defaultdict(set)
        self._invalidation_queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._invalidations: Dict[str, CacheInvalidation] = {}
        self._cascade_rules: Dict[str, List[str]] = {}
        self._running = False
        self._worker_task: Optional[asyncio.Task] = None
        
        # Statistics
        self._stats = {
            "total_invalidations": 0,
            "keys_invalidated": 0,
            "failed_invalidations": 0,
        }
    
    async def start(self) -> None:
        """Start the invalidation worker."""
        if self._running:
            return
        
        self._running = True
        self._worker_task = asyncio.create_task(self._worker())
        logger.info("Cache invalidator started")
    
    async def stop(self) -> None:
        """Stop the invalidation worker."""
        self._running = False
        if self._worker_task:
            self._worker_task.cancel()
            try:
                await self._worker_task
            except asyncio.CancelledError:
                pass
        logger.info("Cache invalidator stopped")
    
    async def _worker(self) -> None:
        """Background worker to process invalidation queue."""
        while self._running:
            try:
                # Get item from queue with timeout
                priority, invalidation_id = await asyncio.wait_for(
                    self._invalidation_queue.get(),
                    timeout=1.0
                )
                
                invalidation = self._invalidations.get(invalidation_id)
                if invalidation:
                    await self._execute_invalidation(invalidation)
                
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Invalidation worker error", error=str(e))
    
    def register_cascade_rule(self, key_pattern: str, related_patterns: List[str]) -> None:
        """
        Register a cascade invalidation rule.
        
        When a key matching key_pattern is invalidated,
        all keys matching related_patterns will also be invalidated.
        
        Example:
            invalidator.register_cascade_rule(
                "app:*",
                ["apps:list:*", "categories:*", "search:*"]
            )
        """
        self._cascade_rules[key_pattern] = related_patterns
        logger.debug("Registered cascade rule", pattern=key_pattern)
    
    def tag_key(self, key: str, tags: List[str]) -> None:
        """
        Tag a cache key for grouped invalidation.
        
        Args:
            key: The cache key
            tags: List of tag names
        """
        for tag_name in tags:
            if tag_name not in self._tags:
                self._tags[tag_name] = CacheTag(tag_name=tag_name)
            
            self._tags[tag_name].add_key(key)
            self._key_tags[key].add(tag_name)
        
        logger.debug("Tagged cache key", key=key, tags=tags)
    
    async def invalidate(
        self,
        pattern: str,
        pattern_type: InvalidationPattern = InvalidationPattern.EXACT,
        priority: InvalidationPriority = InvalidationPriority.NORMAL,
        delay_ms: Optional[int] = None,
    ) -> CacheInvalidation:
        """
        Request cache invalidation.
        
        Args:
            pattern: The pattern to match
            pattern_type: Type of pattern matching
            priority: Invalidation priority
            delay_ms: Optional delay before execution
            
        Returns:
            CacheInvalidation record
        """
        import uuid
        
        invalidation_id = str(uuid.uuid4())
        
        invalidation = CacheInvalidation(
            invalidation_id=invalidation_id,
            pattern=pattern,
            pattern_type=pattern_type,
            priority=priority,
            created_at=datetime.utcnow(),
        )
        
        self._invalidations[invalidation_id] = invalidation
        
        # Calculate priority value (lower = higher priority)
        priority_values = {
            InvalidationPriority.CRITICAL: 0,
            InvalidationPriority.HIGH: 1,
            InvalidationPriority.NORMAL: 2,
            InvalidationPriority.LOW: 3,
        }
        priority_value = priority_values.get(priority, 2)
        
        # Add delay if specified
        if delay_ms:
            await asyncio.sleep(delay_ms / 1000)
        
        # Queue for execution
        await self._invalidation_queue.put((priority_value, invalidation_id))
        
        logger.info(
            "Cache invalidation queued",
            invalidation_id=invalidation_id,
            pattern=pattern,
            pattern_type=pattern_type.value,
            priority=priority.value,
        )
        
        return invalidation
    
    async def invalidate_by_tag(
        self,
        tag_name: str,
        priority: InvalidationPriority = InvalidationPriority.NORMAL,
    ) -> CacheInvalidation:
        """
        Invalidate all keys with a specific tag.
        
        Args:
            tag_name: The tag to invalidate
            priority: Invalidation priority
            
        Returns:
            CacheInvalidation record
        """
        tag = self._tags.get(tag_name)
        if not tag:
            logger.warning("Tag not found for invalidation", tag=tag_name)
            return CacheInvalidation(
                invalidation_id=f"tag_{tag_name}",
                pattern=tag_name,
                pattern_type=InvalidationPattern.TAG,
                priority=priority,
                created_at=datetime.utcnow(),
                affected_keys=[],
            )
        
        # Get all keys for this tag
        keys = list(tag.keys)
        
        # Create invalidation record
        import uuid
        invalidation_id = str(uuid.uuid4())
        
        invalidation = CacheInvalidation(
            invalidation_id=invalidation_id,
            pattern=tag_name,
            pattern_type=InvalidationPattern.TAG,
            priority=priority,
            created_at=datetime.utcnow(),
            affected_keys=keys,
            metadata={"tag_name": tag_name},
        )
        
        self._invalidations[invalidation_id] = invalidation
        
        # Execute immediately for tag-based invalidation
        await self._execute_invalidation(invalidation)
        
        logger.info(
            "Tag-based cache invalidation executed",
            tag=tag_name,
            keys_count=len(keys),
        )
        
        return invalidation
    
    async def _execute_invalidation(self, invalidation: CacheInvalidation) -> None:
        """Execute an invalidation request."""
        try:
            # Find matching keys
            keys = await self._find_matching_keys(
                invalidation.pattern,
                invalidation.pattern_type
            )
            
            # Apply cascade rules
            cascade_keys = self._get_cascade_keys(keys)
            all_keys = set(keys) | cascade_keys
            
            # Execute invalidation
            if self._cache:
                for key in all_keys:
                    try:
                        await self._cache.delete(key)
                    except Exception as e:
                        logger.warning("Failed to invalidate key", key=key, error=str(e))
            
            # Update record
            invalidation.executed_at = datetime.utcnow()
            invalidation.affected_keys = list(all_keys)
            
            # Update statistics
            self._stats["total_invalidations"] += 1
            self._stats["keys_invalidated"] += len(all_keys)
            
            # Clean up tag mappings
            for key in all_keys:
                self._cleanup_key_tags(key)
            
            logger.info(
                "Cache invalidation executed",
                invalidation_id=invalidation.invalidation_id,
                keys_count=len(all_keys),
            )
            
        except Exception as e:
            self._stats["failed_invalidations"] += 1
            logger.error(
                "Cache invalidation failed",
                invalidation_id=invalidation.invalidation_id,
                error=str(e),
            )
    
    async def _find_matching_keys(
        self,
        pattern: str,
        pattern_type: InvalidationPattern,
    ) -> List[str]:
        """Find cache keys matching the pattern."""
        # In a real implementation, this would scan the cache
        # For now, we'll use the tag index
        
        keys = []
        
        if pattern_type == InvalidationPattern.EXACT:
            keys = [pattern]
        
        elif pattern_type == InvalidationPattern.PREFIX:
            # Find all keys in tags that start with pattern
            for tag in self._tags.values():
                for key in tag.keys:
                    if key.startswith(pattern):
                        keys.append(key)
        
        elif pattern_type == InvalidationPattern.SUFFIX:
            for tag in self._tags.values():
                for key in tag.keys:
                    if key.endswith(pattern):
                        keys.append(key)
        
        elif pattern_type == InvalidationPattern.GLOB:
            for tag in self._tags.values():
                for key in tag.keys:
                    if fnmatch.fnmatch(key, pattern):
                        keys.append(key)
        
        elif pattern_type == InvalidationPattern.REGEX:
            regex = re.compile(pattern)
            for tag in self._tags.values():
                for key in tag.keys:
                    if regex.match(key):
                        keys.append(key)
        
        return list(set(keys))  # Remove duplicates
    
    def _get_cascade_keys(self, keys: List[str]) -> Set[str]:
        """Get additional keys to invalidate based on cascade rules."""
        cascade_keys = set()
        
        for key in keys:
            for pattern, related_patterns in self._cascade_rules.items():
                if self._key_matches_pattern(key, pattern):
                    # Find all keys matching related patterns
                    for related_pattern in related_patterns:
                        # Search in tags
                        for tag in self._tags.values():
                            for tagged_key in tag.keys:
                                if self._key_matches_pattern(tagged_key, related_pattern):
                                    cascade_keys.add(tagged_key)
        
        return cascade_keys
    
    def _key_matches_pattern(self, key: str, pattern: str) -> bool:
        """Check if a key matches a pattern."""
        if pattern.endswith("*"):
            return key.startswith(pattern[:-1])
        elif pattern.startswith("*"):
            return key.endswith(pattern[1:])
        elif "*" in pattern:
            return fnmatch.fnmatch(key, pattern)
        else:
            return key == pattern
    
    def _cleanup_key_tags(self, key: str) -> None:
        """Remove a key from all tag mappings."""
        tags = self._key_tags.pop(key, set())
        for tag_name in tags:
            if tag_name in self._tags:
                self._tags[tag_name].remove_key(key)
    
    def get_stats(self) -> Dict[str, Any]:
        """Get invalidation statistics."""
        return {
            **self._stats,
            "tags_count": len(self._tags),
            "queued_invalidations": self._invalidation_queue.qsize(),
        }
    
    def get_invalidation_status(self, invalidation_id: str) -> Optional[Dict[str, Any]]:
        """Get status of an invalidation request."""
        invalidation = self._invalidations.get(invalidation_id)
        if not invalidation:
            return None
        
        return invalidation.to_dict()


# Global instance
cache_invalidator = CacheInvalidator()
