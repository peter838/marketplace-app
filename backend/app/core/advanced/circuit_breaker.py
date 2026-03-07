"""
Circuit Breaker Pattern for External Service Calls

Implements the circuit breaker pattern to prevent cascading failures
when calling external services (databases, APIs, etc.).
"""
import asyncio
import time
from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Any, Callable, Dict, List, Optional, TypeVar, Generic
from functools import wraps

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar('T')


class CircuitState(Enum):
    """Circuit breaker states."""
    CLOSED = auto()      # Normal operation
    OPEN = auto()        # Failing, reject requests
    HALF_OPEN = auto()   # Testing if service recovered


@dataclass
class CircuitBreakerStats:
    """Statistics for circuit breaker."""
    failures: int = 0
    successes: int = 0
    last_failure_time: Optional[float] = None
    last_success_time: Optional[float] = None
    state_changes: int = 0
    rejected_calls: int = 0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "failures": self.failures,
            "successes": self.successes,
            "last_failure_time": self.last_failure_time,
            "last_success_time": self.last_success_time,
            "state_changes": self.state_changes,
            "rejected_calls": self.rejected_calls,
        }


class CircuitBreakerOpen(Exception):
    """Exception raised when circuit breaker is open."""
    
    def __init__(self, service_name: str, retry_after: float):
        self.service_name = service_name
        self.retry_after = retry_after
        super().__init__(f"Circuit breaker open for {service_name}. Retry after {retry_after:.1f}s")


class CircuitBreaker:
    """
    Circuit breaker for external service calls.
    
    Features:
    - Automatic failure detection
    - Configurable thresholds
    - Half-open state for recovery testing
    - Statistics and monitoring
    - Async and sync support
    
    Usage:
        breaker = CircuitBreaker("my_service")
        
        @breaker
        async def call_external_api():
            # Your code here
            pass
    """
    
    def __init__(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        half_open_max_calls: int = 3,
        success_threshold: int = 2,
        expected_exception: type = Exception,
    ):
        """
        Initialize circuit breaker.
        
        Args:
            name: Name of the service being protected
            failure_threshold: Number of failures before opening circuit
            recovery_timeout: Seconds to wait before trying half-open
            half_open_max_calls: Max calls allowed in half-open state
            success_threshold: Successes needed to close circuit from half-open
            expected_exception: Exception type that counts as failure
        """
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout
        self.half_open_max_calls = half_open_max_calls
        self.success_threshold = success_threshold
        self.expected_exception = expected_exception
        
        self._state = CircuitState.CLOSED
        self._stats = CircuitBreakerStats()
        self._half_open_calls = 0
        self._consecutive_successes = 0
        self._lock = asyncio.Lock()
    
    @property
    def state(self) -> CircuitState:
        """Get current circuit state."""
        return self._state
    
    @property
    def stats(self) -> CircuitBreakerStats:
        """Get circuit breaker statistics."""
        return self._stats
    
    async def call(self, func: Callable[..., T], *args, **kwargs) -> T:
        """
        Call a function with circuit breaker protection.
        
        Args:
            func: Function to call
            *args: Positional arguments
            **kwargs: Keyword arguments
            
        Returns:
            Result of func
            
        Raises:
            CircuitBreakerOpen: If circuit is open
            Exception: Original exception if call fails
        """
        async with self._lock:
            await self._update_state()
            
            if self._state == CircuitState.OPEN:
                self._stats.rejected_calls += 1
                retry_after = self._get_retry_after()
                raise CircuitBreakerOpen(self.name, retry_after)
            
            if self._state == CircuitState.HALF_OPEN:
                if self._half_open_calls >= self.half_open_max_calls:
                    self._stats.rejected_calls += 1
                    raise CircuitBreakerOpen(self.name, self.recovery_timeout)
                self._half_open_calls += 1
        
        # Call the function (outside lock)
        try:
            if asyncio.iscoroutinefunction(func):
                result = await func(*args, **kwargs)
            else:
                result = func(*args, **kwargs)
            await self._on_success()
            return result
        except self.expected_exception as e:
            await self._on_failure()
            raise
    
    async def _update_state(self) -> None:
        """Update circuit state based on time and failures."""
        if self._state == CircuitState.OPEN:
            # Check if recovery timeout has passed
            if self._stats.last_failure_time:
                elapsed = time.time() - self._stats.last_failure_time
                if elapsed >= self.recovery_timeout:
                    self._state = CircuitState.HALF_OPEN
                    self._half_open_calls = 0
                    self._consecutive_successes = 0
                    self._stats.state_changes += 1
                    logger.info(
                        "Circuit breaker entering half-open state",
                        service=self.name,
                    )
    
    async def _on_success(self) -> None:
        """Handle successful call."""
        async with self._lock:
            self._stats.successes += 1
            self._stats.last_success_time = time.time()
            
            if self._state == CircuitState.HALF_OPEN:
                self._consecutive_successes += 1
                if self._consecutive_successes >= self.success_threshold:
                    self._state = CircuitState.CLOSED
                    self._stats.state_changes += 1
                    self._stats.failures = 0
                    logger.info(
                        "Circuit breaker closed after recovery",
                        service=self.name,
                    )
    
    async def _on_failure(self) -> None:
        """Handle failed call."""
        async with self._lock:
            self._stats.failures += 1
            self._stats.last_failure_time = time.time()
            
            if self._state == CircuitState.HALF_OPEN:
                # Failure in half-open -> go back to open
                self._state = CircuitState.OPEN
                self._stats.state_changes += 1
                logger.warning(
                    "Circuit breaker reopened after failure in half-open",
                    service=self.name,
                )
            elif self._state == CircuitState.CLOSED:
                if self._stats.failures >= self.failure_threshold:
                    self._state = CircuitState.OPEN
                    self._stats.state_changes += 1
                    logger.warning(
                        "Circuit breaker opened due to failures",
                        service=self.name,
                        failures=self._stats.failures,
                    )
    
    def _get_retry_after(self) -> float:
        """Get seconds until next retry attempt."""
        if not self._stats.last_failure_time:
            return 0.0
        elapsed = time.time() - self._stats.last_failure_time
        return max(0.0, self.recovery_timeout - elapsed)
    
    def __call__(self, func: Callable[..., T]) -> Callable[..., T]:
        """Decorator to wrap function with circuit breaker."""
        @wraps(func)
        async def async_wrapper(*args, **kwargs):
            return await self.call(func, *args, **kwargs)
        
        @wraps(func)
        def sync_wrapper(*args, **kwargs):
            # For sync functions, we need to run in event loop
            try:
                loop = asyncio.get_event_loop()
                if loop.is_running():
                    # We're in an async context, use call_soon
                    return asyncio.run_coroutine_threadsafe(
                        self.call(func, *args, **kwargs),
                        loop
                    ).result()
                else:
                    return loop.run_until_complete(self.call(func, *args, **kwargs))
            except RuntimeError:
                # No event loop, create one
                return asyncio.run(self.call(func, *args, **kwargs))
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    def reset(self) -> None:
        """Manually reset circuit breaker to closed state."""
        self._state = CircuitState.CLOSED
        self._stats = CircuitBreakerStats()
        self._half_open_calls = 0
        self._consecutive_successes = 0
        logger.info("Circuit breaker manually reset", service=self.name)
    
    def to_dict(self) -> Dict[str, Any]:
        """Get circuit breaker status as dictionary."""
        return {
            "name": self.name,
            "state": self._state.name,
            "stats": self._stats.to_dict(),
            "config": {
                "failure_threshold": self.failure_threshold,
                "recovery_timeout": self.recovery_timeout,
                "half_open_max_calls": self.half_open_max_calls,
                "success_threshold": self.success_threshold,
            },
        }


class CircuitBreakerRegistry:
    """Registry for managing multiple circuit breakers."""
    
    def __init__(self):
        self._breakers: Dict[str, CircuitBreaker] = {}
    
    def get_or_create(
        self,
        name: str,
        failure_threshold: int = 5,
        recovery_timeout: float = 30.0,
        **kwargs
    ) -> CircuitBreaker:
        """Get existing circuit breaker or create new one."""
        if name not in self._breakers:
            self._breakers[name] = CircuitBreaker(
                name=name,
                failure_threshold=failure_threshold,
                recovery_timeout=recovery_timeout,
                **kwargs
            )
        return self._breakers[name]
    
    def get(self, name: str) -> Optional[CircuitBreaker]:
        """Get circuit breaker by name."""
        return self._breakers.get(name)
    
    def list_all(self) -> List[Dict[str, Any]]:
        """List all circuit breakers with status."""
        return [breaker.to_dict() for breaker in self._breakers.values()]
    
    def reset_all(self) -> None:
        """Reset all circuit breakers."""
        for breaker in self._breakers.values():
            breaker.reset()


# Global registry
circuit_breaker_registry = CircuitBreakerRegistry()
