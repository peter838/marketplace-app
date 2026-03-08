"""
Tests for Circuit Breaker Pattern
"""
import pytest
import asyncio
import time
from unittest.mock import MagicMock, patch

from app.core.advanced.circuit_breaker import (
    CircuitState,
    CircuitBreakerStats,
    CircuitBreakerOpen,
    CircuitBreaker,
    CircuitBreakerRegistry,
    circuit_breaker_registry,
)


class TestCircuitState:
    """Test CircuitState enum"""
    
    def test_circuit_states(self):
        """Test circuit states exist"""
        assert CircuitState.CLOSED.name == "CLOSED"
        assert CircuitState.OPEN.name == "OPEN"
        assert CircuitState.HALF_OPEN.name == "HALF_OPEN"


class TestCircuitBreakerStats:
    """Test CircuitBreakerStats dataclass"""
    
    def test_default_stats(self):
        """Test default statistics values"""
        stats = CircuitBreakerStats()
        assert stats.failures == 0
        assert stats.successes == 0
        assert stats.last_failure_time is None
        assert stats.last_success_time is None
        assert stats.state_changes == 0
        assert stats.rejected_calls == 0
    
    def test_to_dict(self):
        """Test converting stats to dictionary"""
        stats = CircuitBreakerStats(
            failures=5,
            successes=10,
            last_failure_time=1234567890.0,
            state_changes=2,
        )
        data = stats.to_dict()
        assert data["failures"] == 5
        assert data["successes"] == 10
        assert data["last_failure_time"] == 1234567890.0
        assert data["state_changes"] == 2


class TestCircuitBreakerOpenException:
    """Test CircuitBreakerOpen exception"""
    
    def test_exception_message(self):
        """Test exception message formatting"""
        exc = CircuitBreakerOpen("my_service", 30.0)
        assert "my_service" in str(exc)
        assert "30.0" in str(exc)
        assert exc.service_name == "my_service"
        assert exc.retry_after == 30.0


class TestCircuitBreaker:
    """Test CircuitBreaker class"""
    
    @pytest.fixture
    def breaker(self):
        return CircuitBreaker(
            name="test_service",
            failure_threshold=3,
            recovery_timeout=0.1,
            half_open_max_calls=2,
            success_threshold=2,
        )
    
    def test_initial_state(self, breaker):
        """Test initial circuit state"""
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.failures == 0
    
    @pytest.mark.asyncio
    async def test_successful_call(self, breaker):
        """Test successful function call"""
        async def success_func():
            return "success"
        
        result = await breaker.call(success_func)
        assert result == "success"
        assert breaker.stats.successes == 1
    
    @pytest.mark.asyncio
    async def test_failed_call(self, breaker):
        """Test failed function call"""
        async def fail_func():
            raise ValueError("Test error")
        
        with pytest.raises(ValueError):
            await breaker.call(fail_func)
        
        assert breaker.stats.failures == 1
    
    @pytest.mark.asyncio
    async def test_circuit_opens_after_failures(self, breaker):
        """Test circuit opens after threshold failures"""
        async def fail_func():
            raise ValueError("Test error")
        
        # Trigger failures up to threshold
        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(fail_func)
        
        assert breaker.state == CircuitState.OPEN
        assert breaker.stats.state_changes == 1
    
    @pytest.mark.asyncio
    async def test_circuit_rejects_when_open(self, breaker):
        """Test circuit rejects calls when open"""
        async def fail_func():
            raise ValueError("Test error")
        
        # Open the circuit
        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(fail_func)
        
        assert breaker.state == CircuitState.OPEN
        
        # Next call should be rejected
        with pytest.raises(CircuitBreakerOpen) as exc_info:
            await breaker.call(fail_func)
        
        assert exc_info.value.service_name == "test_service"
        assert breaker.stats.rejected_calls == 1
    
    @pytest.mark.asyncio
    async def test_circuit_transitions_to_half_open(self, breaker):
        """Test circuit transitions to half-open after timeout"""
        async def fail_func():
            raise ValueError("Test error")
        
        async def success_func():
            return "success"
        
        # Open the circuit
        for _ in range(3):
            with pytest.raises(ValueError):
                await breaker.call(fail_func)
        
        assert breaker.state == CircuitState.OPEN
        
        # Wait for recovery timeout
        await asyncio.sleep(0.15)
        
        # Next call should trigger state check and transition to half-open
        # Then succeed and stay in half-open (need 2 successes to close)
        result = await breaker.call(success_func)
        
        # Should be in half-open now
        assert breaker.state == CircuitState.HALF_OPEN
    
    @pytest.mark.asyncio
    async def test_half_open_limits_calls(self, breaker):
        """Test half-open state limits concurrent calls"""
        async def success_func():
            return "success"
        
        # Manually set to half-open
        breaker._state = CircuitState.HALF_OPEN
        breaker._half_open_calls = 2  # At max
        
        with pytest.raises(CircuitBreakerOpen):
            await breaker.call(success_func)
        
        assert breaker.stats.rejected_calls == 1
    
    @pytest.mark.asyncio
    async def test_success_in_half_open_closes_circuit(self, breaker):
        """Test successes in half-open close the circuit"""
        async def success_func():
            return "success"
        
        # Manually set to half-open
        breaker._state = CircuitState.HALF_OPEN
        breaker._consecutive_successes = 0
        
        # Need 2 consecutive successes to close
        await breaker.call(success_func)
        assert breaker.state == CircuitState.HALF_OPEN
        
        await breaker.call(success_func)
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.state_changes == 1
    
    @pytest.mark.asyncio
    async def test_failure_in_half_open_reopens_circuit(self, breaker):
        """Test failure in half-open reopens the circuit"""
        async def fail_func():
            raise ValueError("Test error")
        
        # Manually set to half-open
        breaker._state = CircuitState.HALF_OPEN
        breaker._consecutive_successes = 1
        
        with pytest.raises(ValueError):
            await breaker.call(fail_func)
        
        assert breaker.state == CircuitState.OPEN
    
    @pytest.mark.asyncio
    async def test_sync_function_call(self, breaker):
        """Test calling synchronous function"""
        def sync_func():
            return "sync success"
        
        result = await breaker.call(sync_func)
        assert result == "sync success"
    
    def test_decorator_async(self):
        """Test decorator with async function"""
        breaker = CircuitBreaker("decorator_test")
        
        @breaker
        async def async_func():
            return "decorated"
        
        result = asyncio.run(async_func())
        assert result == "decorated"
    
    def test_reset(self):
        """Test manual reset"""
        breaker = CircuitBreaker("reset_test")
        breaker._state = CircuitState.OPEN
        breaker._stats.failures = 10
        
        breaker.reset()
        
        assert breaker.state == CircuitState.CLOSED
        assert breaker.stats.failures == 0
        assert breaker.stats.successes == 0
    
    def test_to_dict(self, breaker):
        """Test converting breaker to dictionary"""
        data = breaker.to_dict()
        assert data["name"] == "test_service"
        assert data["state"] == "CLOSED"
        assert "stats" in data
        assert "config" in data
        assert data["config"]["failure_threshold"] == 3
    
    def test_get_retry_after(self, breaker):
        """Test retry after calculation"""
        # No failure time set
        retry = breaker._get_retry_after()
        assert retry == 0.0
        
        # Set failure time
        breaker._stats.last_failure_time = time.time()
        retry = breaker._get_retry_after()
        assert 0.0 <= retry <= 1.0


class TestCircuitBreakerRegistry:
    """Test CircuitBreakerRegistry"""
    
    @pytest.fixture
    def registry(self):
        return CircuitBreakerRegistry()
    
    def test_get_or_create_new(self, registry):
        """Test creating new circuit breaker"""
        breaker = registry.get_or_create("service1")
        assert breaker.name == "service1"
        assert breaker.state == CircuitState.CLOSED
    
    def test_get_or_create_existing(self, registry):
        """Test getting existing circuit breaker"""
        breaker1 = registry.get_or_create("service1")
        breaker2 = registry.get_or_create("service1")
        assert breaker1 is breaker2
    
    def test_get_existing(self, registry):
        """Test getting existing breaker"""
        registry.get_or_create("service1")
        breaker = registry.get("service1")
        assert breaker is not None
        assert breaker.name == "service1"
    
    def test_get_nonexistent(self, registry):
        """Test getting non-existent breaker returns None"""
        breaker = registry.get("nonexistent")
        assert breaker is None
    
    def test_list_all(self, registry):
        """Test listing all breakers"""
        registry.get_or_create("service1")
        registry.get_or_create("service2")
        
        all_breakers = registry.list_all()
        assert len(all_breakers) == 2
        assert all_breakers[0]["name"] in ["service1", "service2"]
    
    def test_reset_all(self, registry):
        """Test resetting all breakers"""
        breaker1 = registry.get_or_create("service1")
        breaker2 = registry.get_or_create("service2")
        
        breaker1._state = CircuitState.OPEN
        breaker2._state = CircuitState.OPEN
        
        registry.reset_all()
        
        assert breaker1.state == CircuitState.CLOSED
        assert breaker2.state == CircuitState.CLOSED


class TestGlobalRegistry:
    """Test global circuit_breaker_registry"""
    
    def test_global_registry_exists(self):
        """Test global registry is available"""
        assert circuit_breaker_registry is not None
        assert isinstance(circuit_breaker_registry, CircuitBreakerRegistry)
