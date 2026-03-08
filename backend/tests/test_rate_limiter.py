"""
Tests for Rate Limiter
"""
import pytest
import asyncio
import time
from unittest.mock import MagicMock, AsyncMock, patch

from app.core.rate_limiter import (
    RateLimitResult,
    RateLimitStorage,
    MemoryStorage,
    RedisStorage,
    RateLimiter,
    get_rate_limiter,
    rate_limit,
)


class TestRateLimitResult:
    """Test RateLimitResult dataclass"""
    
    def test_rate_limit_result_creation(self):
        """Test creating RateLimitResult"""
        result = RateLimitResult(
            allowed=True,
            remaining=50,
            reset_time=1234567890,
            limit=100,
            window=60,
        )
        assert result.allowed is True
        assert result.remaining == 50
        assert result.reset_time == 1234567890
        assert result.limit == 100
        assert result.window == 60
        assert result.retry_after is None
    
    def test_rate_limit_result_with_retry(self):
        """Test RateLimitResult with retry_after"""
        result = RateLimitResult(
            allowed=False,
            remaining=0,
            reset_time=1234567890,
            limit=100,
            window=60,
            retry_after=30,
        )
        assert result.allowed is False
        assert result.retry_after == 30


class TestMemoryStorage:
    """Test MemoryStorage backend"""
    
    @pytest.fixture
    def storage(self):
        return MemoryStorage()
    
    @pytest.mark.asyncio
    async def test_increment_new_key(self, storage):
        """Test incrementing a new key"""
        count = await storage.increment("test_key", 60)
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_increment_existing_key(self, storage):
        """Test incrementing an existing key"""
        await storage.increment("test_key", 60)
        count = await storage.increment("test_key", 60)
        assert count == 2
    
    @pytest.mark.asyncio
    async def test_increment_expired_key(self, storage):
        """Test incrementing an expired key resets it"""
        # Increment with very short window
        await storage.increment("test_key", 0.01)
        # Wait for expiry
        await asyncio.sleep(0.02)
        # Should reset to 1
        count = await storage.increment("test_key", 60)
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_get_existing_key(self, storage):
        """Test getting count for existing key"""
        await storage.increment("test_key", 60)
        count = await storage.get("test_key")
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_get_nonexistent_key(self, storage):
        """Test getting count for non-existent key"""
        count = await storage.get("nonexistent")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_get_expired_key(self, storage):
        """Test getting count for expired key returns 0"""
        await storage.increment("test_key", 0.01)
        await asyncio.sleep(0.02)
        count = await storage.get("test_key")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_reset_existing_key(self, storage):
        """Test resetting an existing key"""
        await storage.increment("test_key", 60)
        await storage.reset("test_key")
        count = await storage.get("test_key")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_reset_nonexistent_key(self, storage):
        """Test resetting a non-existent key doesn't error"""
        await storage.reset("nonexistent")  # Should not raise
    
    @pytest.mark.asyncio
    async def test_ttl_existing_key(self, storage):
        """Test getting TTL for existing key"""
        await storage.increment("test_key", 60)
        ttl = await storage.ttl("test_key")
        assert 0 < ttl <= 60
    
    @pytest.mark.asyncio
    async def test_ttl_nonexistent_key(self, storage):
        """Test getting TTL for non-existent key returns 0"""
        ttl = await storage.ttl("nonexistent")
        assert ttl == 0
    
    @pytest.mark.asyncio
    async def test_ttl_expired_key(self, storage):
        """Test getting TTL for expired key returns 0"""
        await storage.increment("test_key", 0.01)
        await asyncio.sleep(0.02)
        ttl = await storage.ttl("test_key")
        assert ttl == 0
    
    @pytest.mark.asyncio
    async def test_cleanup_removes_expired(self, storage):
        """Test cleanup removes expired entries"""
        await storage.increment("key1", 60)
        await storage.increment("key2", 0.01)
        await asyncio.sleep(0.02)
        
        await storage.cleanup()
        
        assert "key1" in storage._storage
        assert "key2" not in storage._storage


class TestRedisStorage:
    """Test RedisStorage backend"""
    
    @pytest.mark.asyncio
    async def test_redis_storage_init(self):
        """Test RedisStorage initialization"""
        storage = RedisStorage("redis://localhost:6379")
        assert storage._redis_url == "redis://localhost:6379"
        assert storage._redis is None
    
    @pytest.mark.asyncio
    async def test_redis_increment_fallback_on_error(self):
        """Test increment falls back to 0 on error"""
        storage = RedisStorage("redis://invalid:6379")
        
        # Mock to simulate connection error
        with patch.object(storage, '_get_redis', side_effect=Exception("Connection failed")):
            count = await storage.increment("key", 60)
            assert count == 0
    
    @pytest.mark.asyncio
    async def test_redis_get_fallback_on_error(self):
        """Test get falls back to 0 on error"""
        storage = RedisStorage("redis://invalid:6379")
        
        with patch.object(storage, '_get_redis', side_effect=Exception("Connection failed")):
            count = await storage.get("key")
            assert count == 0
    
    @pytest.mark.asyncio
    async def test_redis_reset_fallback_on_error(self):
        """Test reset doesn't error on connection failure"""
        storage = RedisStorage("redis://invalid:6379")
        
        with patch.object(storage, '_get_redis', side_effect=Exception("Connection failed")):
            await storage.reset("key")  # Should not raise
    
    @pytest.mark.asyncio
    async def test_redis_ttl_fallback_on_error(self):
        """Test ttl falls back to 0 on error"""
        storage = RedisStorage("redis://invalid:6379")
        
        with patch.object(storage, '_get_redis', side_effect=Exception("Connection failed")):
            ttl = await storage.ttl("key")
            assert ttl == 0


class TestRateLimiter:
    """Test RateLimiter class"""
    
    @pytest.fixture
    def limiter(self):
        return RateLimiter(MemoryStorage())
    
    def test_parse_limit_valid(self, limiter):
        """Test parsing valid limit strings"""
        assert limiter._parse_limit("100/minute") == (100, 60)
        assert limiter._parse_limit("10/second") == (10, 1)
        assert limiter._parse_limit("1000/hour") == (1000, 3600)
        assert limiter._parse_limit("5000/day") == (5000, 86400)
    
    def test_parse_limit_invalid_format(self, limiter):
        """Test parsing invalid limit string raises error"""
        with pytest.raises(ValueError):
            limiter._parse_limit("invalid")
    
    def test_parse_limit_unknown_unit(self, limiter):
        """Test parsing limit with unknown unit defaults to 60"""
        # Unknown units default to 60 seconds
        result = limiter._parse_limit("100/unknown")
        assert result == (100, 60)
    
    def test_make_key(self, limiter):
        """Test key creation"""
        key = limiter._make_key("192.168.1.1", "default")
        assert key == "ratelimit:default:192.168.1.1"
    
    @pytest.mark.asyncio
    async def test_check_allowed(self, limiter):
        """Test check allows request within limit"""
        result = await limiter.check("user1", "default")
        assert result.allowed is True
        assert result.remaining == 99  # 100 - 1
        assert result.limit == 100
    
    @pytest.mark.asyncio
    async def test_check_denied(self, limiter):
        """Test check denies request over limit"""
        # Use strict limit (10/minute)
        for _ in range(10):
            await limiter.check("user1", "strict")
        
        result = await limiter.check("user1", "strict")
        assert result.allowed is False
        assert result.remaining == 0
        assert result.retry_after is not None
    
    @pytest.mark.asyncio
    async def test_check_with_custom_limit(self, limiter):
        """Test check with custom limit string"""
        result = await limiter.check("user1", "5/minute")
        assert result.allowed is True
        assert result.remaining == 4
        assert result.limit == 5
    
    @pytest.mark.asyncio
    async def test_check_with_invalid_limit_uses_default(self, limiter):
        """Test check with invalid limit string uses default"""
        result = await limiter.check("user1", "invalid-format")
        assert result.allowed is True
        assert result.limit == 100  # Default limit
    
    @pytest.mark.asyncio
    async def test_check_with_key_prefix(self, limiter):
        """Test check with key prefix"""
        result = await limiter.check("user1", "default", key_prefix="api")
        assert result.allowed is True
    
    @pytest.mark.asyncio
    async def test_is_allowed(self, limiter):
        """Test is_allowed helper"""
        assert await limiter.is_allowed("user1", "default") is True
    
    @pytest.mark.asyncio
    async def test_reset(self, limiter):
        """Test reset clears counter"""
        await limiter.check("user1", "default")
        await limiter.reset("user1", "default")
        result = await limiter.check("user1", "default")
        assert result.remaining == 99  # Reset and used 1


class TestGetRateLimiter:
    """Test get_rate_limiter function"""
    
    def test_get_rate_limiter_singleton(self):
        """Test get_rate_limiter returns singleton"""
        limiter1 = get_rate_limiter()
        limiter2 = get_rate_limiter()
        assert limiter1 is limiter2
    
    def test_get_rate_limiter_uses_memory_storage_without_redis(self):
        """Test that rate limiter uses memory storage when REDIS_URL not set"""
        with patch.object(settings, 'REDIS_URL', None):
            # Reset global instance
            import app.core.rate_limiter as rl_module
            rl_module._rate_limiter = None
            
            limiter = get_rate_limiter()
            assert isinstance(limiter._storage, MemoryStorage)


class TestRateLimitDecorator:
    """Test rate_limit decorator"""
    
    @pytest.mark.asyncio
    async def test_rate_limit_decorator_allows_under_limit(self):
        """Test decorator allows calls under limit"""
        # Reset global instance to use memory storage
        import app.core.rate_limiter as rl_module
        rl_module._rate_limiter = RateLimiter(MemoryStorage())
        
        @rate_limit("10/minute")
        async def test_func(identifier):
            return "success"
        
        result = await test_func("user1")
        assert result == "success"
    
    @pytest.mark.asyncio
    async def test_rate_limit_decorator_blocks_over_limit(self):
        """Test decorator blocks calls over limit"""
        import app.core.rate_limiter as rl_module
        rl_module._rate_limiter = RateLimiter(MemoryStorage())
        
        @rate_limit("2/minute")
        async def test_func(identifier):
            return "success"
        
        # Make 2 allowed calls
        await test_func("user1")
        await test_func("user1")
        
        # Third call should be blocked
        from app.core.api_responses import RateLimitException
        with pytest.raises(RateLimitException):
            await test_func("user1")
    
    @pytest.mark.asyncio
    async def test_rate_limit_decorator_with_key_func(self):
        """Test decorator with custom key function"""
        import app.core.rate_limiter as rl_module
        rl_module._rate_limiter = RateLimiter(MemoryStorage())
        
        def custom_key(obj):
            return obj.user_id
        
        class User:
            def __init__(self, user_id):
                self.user_id = user_id
        
        @rate_limit("10/minute", key_func=custom_key)
        async def test_func(user):
            return "success"
        
        user = User("user123")
        result = await test_func(user)
        assert result == "success"


# Import settings at module level for tests
from app.core.config import settings
