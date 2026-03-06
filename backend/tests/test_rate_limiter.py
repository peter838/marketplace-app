"""
Tests for rate limiter module.
"""
import asyncio
import pytest

from app.core.rate_limiter import (
    RateLimitStorage,
    MemoryStorage,
    RateLimiter,
    RateLimitResult,
)
from app.core.api_responses import RateLimitException


class TestMemoryStorage:
    """Test in-memory rate limit storage."""
    
    @pytest.fixture
    def storage(self):
        return MemoryStorage()
    
    @pytest.mark.asyncio
    async def test_increment(self, storage):
        count = await storage.increment("key1", 60)
        assert count == 1
        
        count = await storage.increment("key1", 60)
        assert count == 2
    
    @pytest.mark.asyncio
    async def test_get(self, storage):
        await storage.increment("key2", 60)
        count = await storage.get("key2")
        assert count == 1
    
    @pytest.mark.asyncio
    async def test_get_nonexistent(self, storage):
        count = await storage.get("nonexistent")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_reset(self, storage):
        await storage.increment("key3", 60)
        await storage.reset("key3")
        count = await storage.get("key3")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_ttl(self, storage):
        await storage.increment("key4", 60)
        ttl = await storage.ttl("key4")
        assert 0 < ttl <= 60
    
    @pytest.mark.asyncio
    async def test_window_expiration(self, storage):
        # Increment with very short window
        await storage.increment("key5", 0)
        
        # Wait a bit
        await asyncio.sleep(0.1)
        
        # Should be expired
        count = await storage.get("key5")
        assert count == 0
    
    @pytest.mark.asyncio
    async def test_cleanup(self, storage):
        await storage.increment("expired_key", 0)
        await asyncio.sleep(0.1)
        await storage.cleanup()
        # Should not raise error


class TestRateLimiter:
    """Test rate limiter functionality."""
    
    @pytest.fixture
    def limiter(self):
        storage = MemoryStorage()
        return RateLimiter(storage)
    
    @pytest.mark.asyncio
    async def test_check_allowed(self, limiter):
        result = await limiter.check("user1", "100/minute")
        assert result.allowed is True
        assert result.remaining == 99
        assert result.limit == 100
    
    @pytest.mark.asyncio
    async def test_check_denied(self, limiter):
        # Exhaust limit
        for i in range(10):
            await limiter.check("user2", "10/minute")
        
        result = await limiter.check("user2", "10/minute")
        assert result.allowed is False
        assert result.remaining == 0
        assert result.retry_after is not None
    
    @pytest.mark.asyncio
    async def test_check_default_limits(self, limiter):
        result = await limiter.check("user3", "default")
        assert result.limit == 100
        
        result = await limiter.check("user4", "admin")
        assert result.limit == 30
    
    @pytest.mark.asyncio
    async def test_is_allowed(self, limiter):
        assert await limiter.is_allowed("user5", "100/minute") is True
        
        # Exhaust limit
        for i in range(100):
            await limiter.check("user6", "100/minute")
        
        assert await limiter.is_allowed("user6", "100/minute") is False
    
    @pytest.mark.asyncio
    async def test_reset(self, limiter):
        # Use up some quota
        await limiter.check("user7", "10/minute")
        await limiter.check("user7", "10/minute")
        
        # Reset
        await limiter.reset("user7", "10/minute")
        
        # Should be allowed again
        result = await limiter.check("user7", "10/minute")
        assert result.remaining == 9  # First check after reset
    
    def test_parse_limit(self, limiter):
        count, window = limiter._parse_limit("50/minute")
        assert count == 50
        assert window == 60
        
        count, window = limiter._parse_limit("1000/hour")
        assert count == 1000
        assert window == 3600
        
        count, window = limiter._parse_limit("10000/day")
        assert count == 10000
        assert window == 86400
    
    def test_parse_limit_invalid(self, limiter):
        with pytest.raises(ValueError):
            limiter._parse_limit("invalid")
        
        with pytest.raises(ValueError):
            limiter._parse_limit("100")


class TestRateLimitResult:
    """Test rate limit result structure."""
    
    def test_allowed_result(self):
        result = RateLimitResult(
            allowed=True,
            remaining=50,
            reset_time=1234567890,
            limit=100,
            window=60,
        )
        assert result.allowed is True
        assert result.retry_after is None
    
    def test_denied_result(self):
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
