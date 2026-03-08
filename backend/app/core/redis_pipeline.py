"""
Redis Pipelining for Batch Operations

Provides efficient batch operations using Redis pipelines.
"""
from typing import List, Dict, Any, Optional, Tuple, Union
from dataclasses import dataclass
from enum import Enum

from app.core.logging import get_logger

logger = get_logger(__name__)


class PipelineOperation(Enum):
    """Supported pipeline operations."""
    GET = "get"
    SET = "set"
    DELETE = "delete"
    INCR = "incr"
    EXPIRE = "expire"
    HGET = "hget"
    HSET = "hset"
    HDEL = "hdel"
    HGETALL = "hgetall"
    LPUSH = "lpush"
    RPUSH = "rpush"
    LPOP = "lpop"
    RPOP = "rpop"
    LRANGE = "lrange"
    SADD = "sadd"
    SREM = "srem"
    SMEMBERS = "smembers"


@dataclass
class PipelineCommand:
    """A single pipeline command."""
    operation: PipelineOperation
    key: str
    value: Optional[Any] = None
    args: Optional[Tuple] = None
    kwargs: Optional[Dict] = None


class RedisPipeline:
    """
    Batch operation handler for Redis.
    
    Queues multiple operations and executes them in a single pipeline,
    reducing round-trip time.
    """
    
    def __init__(self, redis_client=None):
        self._redis = redis_client
        self._commands: List[PipelineCommand] = []
    
    def _get_redis(self):
        """Get Redis client."""
        if self._redis is None:
            # Import here to avoid circular dependency
            from app.core.cache import get_cache
            cache = get_cache()
            # Try to get underlying Redis client
            if hasattr(cache, '_redis'):
                self._redis = cache._redis
            else:
                raise RuntimeError("Redis not available")
        return self._redis
    
    def get(self, key: str) -> "RedisPipeline":
        """Add GET operation."""
        self._commands.append(PipelineCommand(PipelineOperation.GET, key))
        return self
    
    def set(
        self,
        key: str,
        value: Any,
        ttl: Optional[int] = None,
    ) -> "RedisPipeline":
        """Add SET operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.SET, key, value,
            kwargs={"ex": ttl}
        ))
        return self
    
    def delete(self, key: str) -> "RedisPipeline":
        """Add DELETE operation."""
        self._commands.append(PipelineCommand(PipelineOperation.DELETE, key))
        return self
    
    def incr(self, key: str, amount: int = 1) -> "RedisPipeline":
        """Add INCR operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.INCR, key,
            args=(amount,)
        ))
        return self
    
    def expire(self, key: str, ttl: int) -> "RedisPipeline":
        """Add EXPIRE operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.EXPIRE, key,
            args=(ttl,)
        ))
        return self
    
    def hget(self, key: str, field: str) -> "RedisPipeline":
        """Add HGET operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.HGET, key,
            args=(field,)
        ))
        return self
    
    def hset(self, key: str, field: str, value: Any) -> "RedisPipeline":
        """Add HSET operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.HSET, key, value,
            args=(field,)
        ))
        return self
    
    def hgetall(self, key: str) -> "RedisPipeline":
        """Add HGETALL operation."""
        self._commands.append(PipelineCommand(PipelineOperation.HGETALL, key))
        return self
    
    def lpush(self, key: str, *values) -> "RedisPipeline":
        """Add LPUSH operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.LPUSH, key,
            args=values
        ))
        return self
    
    def lrange(self, key: str, start: int, end: int) -> "RedisPipeline":
        """Add LRANGE operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.LRANGE, key,
            args=(start, end)
        ))
        return self
    
    def sadd(self, key: str, *members) -> "RedisPipeline":
        """Add SADD operation."""
        self._commands.append(PipelineCommand(
            PipelineOperation.SADD, key,
            args=members
        ))
        return self
    
    def smembers(self, key: str) -> "RedisPipeline":
        """Add SMEMBERS operation."""
        self._commands.append(PipelineCommand(PipelineOperation.SMEMBERS, key))
        return self
    
    async def execute(self) -> List[Any]:
        """Execute all queued commands in a pipeline."""
        if not self._commands:
            return []
        
        redis = self._get_redis()
        
        # Build pipeline
        pipe = redis.pipeline()
        
        for cmd in self._commands:
            method = getattr(pipe, cmd.operation.value)
            args = cmd.args or ()
            kwargs = cmd.kwargs or {}
            
            if cmd.operation == PipelineOperation.SET:
                method(cmd.key, cmd.value, **kwargs)
            elif cmd.operation in (PipelineOperation.HSET,):
                method(cmd.key, *args, cmd.value)
            else:
                method(cmd.key, *args, **kwargs)
        
        # Execute pipeline
        try:
            results = await pipe.execute()
            logger.debug(
                "Pipeline executed",
                commands=len(self._commands),
            )
            return results
        except Exception as e:
            logger.error("Pipeline execution failed", error=str(e))
            raise
        finally:
            # Clear commands
            self._commands = []
    
    def clear(self) -> None:
        """Clear queued commands without executing."""
        self._commands = []
    
    def __len__(self) -> int:
        """Get number of queued commands."""
        return len(self._commands)


class BatchOperations:
    """
    High-level batch operations using Redis pipelines.
    """
    
    def __init__(self, redis_client=None):
        self._redis = redis_client
    
    def _get_redis(self):
        """Get Redis client."""
        if self._redis is None:
            from app.core.cache import get_cache
            cache = get_cache()
            if hasattr(cache, '_redis'):
                self._redis = cache._redis
            else:
                raise RuntimeError("Redis not available")
        return self._redis
    
    async def mget(self, keys: List[str]) -> Dict[str, Any]:
        """Get multiple keys efficiently."""
        if not keys:
            return {}
        
        pipe = RedisPipeline(self._get_redis())
        for key in keys:
            pipe.get(key)
        
        results = await pipe.execute()
        return {key: value for key, value in zip(keys, results) if value is not None}
    
    async def mset(self, mapping: Dict[str, Any], ttl: Optional[int] = None) -> bool:
        """Set multiple keys efficiently."""
        if not mapping:
            return True
        
        pipe = RedisPipeline(self._get_redis())
        for key, value in mapping.items():
            pipe.set(key, value, ttl=ttl)
        
        await pipe.execute()
        return True
    
    async def mdelete(self, keys: List[str]) -> int:
        """Delete multiple keys efficiently."""
        if not keys:
            return 0
        
        pipe = RedisPipeline(self._get_redis())
        for key in keys:
            pipe.delete(key)
        
        results = await pipe.execute()
        return sum(1 for r in results if r)
    
    async def hash_mget(self, key: str, fields: List[str]) -> Dict[str, Any]:
        """Get multiple hash fields efficiently."""
        if not fields:
            return {}
        
        pipe = RedisPipeline(self._get_redis())
        for field in fields:
            pipe.hget(key, field)
        
        results = await pipe.execute()
        return {field: value for field, value in zip(fields, results) if value is not None}
    
    async def hash_mset(self, key: str, mapping: Dict[str, Any]) -> bool:
        """Set multiple hash fields efficiently."""
        if not mapping:
            return True
        
        redis = self._get_redis()
        # Use hmset for bulk hash operations
        await redis.hset(key, mapping=mapping)
        return True
