"""
Zero-Downtime Deployment Module

Provides graceful deployment capabilities with:
- Health check coordination
- Connection draining
- Rolling update support
- Deployment verification
"""

import asyncio
import logging
import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Callable, Dict, List, Optional, Any
from contextlib import asynccontextmanager
import json

logger = logging.getLogger(__name__)


class DeploymentStatus(Enum):
    """Deployment status states."""
    PENDING = "pending"
    STARTING = "starting"
    DRAINING = "draining"
    READY = "ready"
    VERIFYING = "verifying"
    COMPLETED = "completed"
    FAILED = "failed"
    ROLLING_BACK = "rolling_back"


@dataclass
class DeploymentConfig:
    """Configuration for zero-downtime deployment."""
    drain_timeout_seconds: float = 30.0
    health_check_interval: float = 5.0
    verification_timeout: float = 60.0
    max_concurrent_requests: int = 100
    graceful_shutdown_delay: float = 5.0
    rollback_on_failure: bool = True
    readiness_probe_path: str = "/health/ready"
    liveness_probe_path: str = "/health/live"
    custom_checks: List[Callable[[], bool]] = field(default_factory=list)


@dataclass
class DeploymentState:
    """Current deployment state."""
    status: DeploymentStatus = DeploymentStatus.PENDING
    version: str = ""
    start_time: float = field(default_factory=time.time)
    active_connections: int = 0
    drained_connections: int = 0
    errors: List[str] = field(default_factory=list)
    metrics: Dict[str, Any] = field(default_factory=dict)


class ConnectionDrainer:
    """Manages graceful connection draining during deployment."""
    
    def __init__(self, timeout_seconds: float = 30.0):
        self.timeout_seconds = timeout_seconds
        self.active_connections: Dict[str, float] = {}
        self._lock = asyncio.Lock()
        self._draining = False
        
    async def acquire(self, connection_id: str) -> bool:
        """Acquire a new connection. Returns False if draining."""
        async with self._lock:
            if self._draining:
                return False
            self.active_connections[connection_id] = time.time()
            return True
    
    async def release(self, connection_id: str):
        """Release a connection."""
        async with self._lock:
            self.active_connections.pop(connection_id, None)
    
    async def start_draining(self) -> int:
        """Start draining connections. Returns number of active connections."""
        async with self._lock:
            self._draining = True
            return len(self.active_connections)
    
    async def wait_for_drain(self) -> bool:
        """Wait for all connections to drain. Returns True if successful."""
        start_time = time.time()
        
        while time.time() - start_time < self.timeout_seconds:
            async with self._lock:
                if not self.active_connections:
                    return True
            await asyncio.sleep(0.5)
        
        # Timeout reached
        async with self._lock:
            remaining = len(self.active_connections)
            if remaining > 0:
                logger.warning(f"Drain timeout: {remaining} connections still active")
                return False
            return True
    
    def get_stats(self) -> Dict[str, int]:
        """Get connection statistics."""
        return {
            "active": len(self.active_connections),
            "draining": self._draining
        }


class HealthCheckCoordinator:
    """Coordinates health checks during deployment."""
    
    def __init__(self, config: DeploymentConfig):
        self.config = config
        self._checks: List[Callable[[], bool]] = []
        self._is_healthy = True
        self._last_check_time = 0.0
        
    def register_check(self, check: Callable[[], bool]):
        """Register a health check function."""
        self._checks.append(check)
        
    async def run_checks(self) -> bool:
        """Run all health checks."""
        self._last_check_time = time.time()
        
        for check in self._checks:
            try:
                if not check():
                    self._is_healthy = False
                    return False
            except Exception as e:
                logger.error(f"Health check failed: {e}")
                self._is_healthy = False
                return False
        
        # Run custom checks from config
        for check in self.config.custom_checks:
            try:
                if not check():
                    self._is_healthy = False
                    return False
            except Exception as e:
                logger.error(f"Custom health check failed: {e}")
                self._is_healthy = False
                return False
        
        self._is_healthy = True
        return True
    
    async def wait_for_healthy(self, timeout: float) -> bool:
        """Wait for all health checks to pass."""
        start_time = time.time()
        
        while time.time() - start_time < timeout:
            if await self.run_checks():
                return True
            await asyncio.sleep(self.config.health_check_interval)
        
        return False
    
    def is_healthy(self) -> bool:
        """Get current health status."""
        return self._is_healthy


class DeploymentVerifier:
    """Verifies deployment success."""
    
    def __init__(self, config: DeploymentConfig):
        self.config = config
        self._verifications: List[Callable[[], bool]] = []
        
    def add_verification(self, check: Callable[[], bool]):
        """Add a verification check."""
        self._verifications.append(check)
        
    async def verify(self) -> Dict[str, Any]:
        """Run all verifications."""
        results = {
            "passed": [],
            "failed": [],
            "total": len(self._verifications),
            "success": True
        }
        
        for i, check in enumerate(self._verifications):
            try:
                if check():
                    results["passed"].append(f"check_{i}")
                else:
                    results["failed"].append(f"check_{i}")
                    results["success"] = False
            except Exception as e:
                results["failed"].append(f"check_{i}: {e}")
                results["success"] = False
        
        return results


class ZeroDowntimeDeployer:
    """Main class for zero-downtime deployments."""
    
    def __init__(self, config: Optional[DeploymentConfig] = None):
        self.config = config or DeploymentConfig()
        self.state = DeploymentState()
        self.drainer = ConnectionDrainer(self.config.drain_timeout_seconds)
        self.health_coordinator = HealthCheckCoordinator(self.config)
        self.verifier = DeploymentVerifier(self.config)
        self._callbacks: Dict[DeploymentStatus, List[Callable]] = {
            status: [] for status in DeploymentStatus
        }
        
    def on_status_change(self, status: DeploymentStatus, callback: Callable):
        """Register a callback for status changes."""
        self._callbacks[status].append(callback)
        
    def _trigger_callbacks(self, status: DeploymentStatus):
        """Trigger callbacks for a status."""
        for callback in self._callbacks[status]:
            try:
                callback()
            except Exception as e:
                logger.error(f"Status callback failed: {e}")
    
    def _set_status(self, status: DeploymentStatus):
        """Set deployment status and trigger callbacks."""
        old_status = self.state.status
        self.state.status = status
        logger.info(f"Deployment status: {old_status.value} -> {status.value}")
        self._trigger_callbacks(status)
    
    @asynccontextmanager
    async def connection(self, connection_id: str):
        """Context manager for handling connections during deployment."""
        if not await self.drainer.acquire(connection_id):
            raise RuntimeError("Server is