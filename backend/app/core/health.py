"""Health check endpoints with dependency checks."""
import asyncio
from datetime import datetime, timezone
from typing import Dict, List, Optional
from enum import Enum

import httpx

from app.core.config import settings
from app.core.cache import get_cache
from app.db.supabase import get_supabase_client


class HealthStatus(Enum):
    """Health check status."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    UNKNOWN = "unknown"


class HealthCheck:
    """Health check manager."""
    
    def __init__(self):
        self.checks: Dict[str, callable] = {}
        self.start_time = datetime.now(timezone.utc)
    
    def register(self, name: str, check_func: callable):
        """Register a health check."""
        self.checks[name] = check_func
    
    async def check_supabase(self) -> Dict:
        """Check Supabase database connection."""
        try:
            client = get_supabase_client()
            # Try a simple query
            response = client.table("app_categories").select("count").limit(1).execute()
            return {
                "status": HealthStatus.HEALTHY.value,
                "response_time_ms": 0,  # Would measure in real implementation
                "message": "Connected",
            }
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY.value,
                "error": str(e),
                "message": "Connection failed",
            }
    
    async def check_cache(self) -> Dict:
        """Check cache connection."""
        try:
            cache = get_cache()
            healthy = await cache.health_check()
            return {
                "status": HealthStatus.HEALTHY.value if healthy else HealthStatus.UNHEALTHY.value,
                "message": "Connected" if healthy else "Health check failed",
            }
        except Exception as e:
            return {
                "status": HealthStatus.UNHEALTHY.value,
                "error": str(e),
                "message": "Connection failed",
            }
    
    async def check_external_apis(self) -> Dict:
        """Check external API dependencies."""
        # Currently no external APIs, but placeholder for future
        return {
            "status": HealthStatus.HEALTHY.value,
            "message": "No external dependencies",
        }
    
    async def run_checks(self) -> Dict:
        """Run all health checks."""
        results = {}
        
        # Run all checks concurrently
        check_tasks = {
            "database": self.check_supabase(),
            "cache": self.check_cache(),
            "external_apis": self.check_external_apis(),
        }
        
        for name, task in check_tasks.items():
            try:
                results[name] = await asyncio.wait_for(
                    task,
                    timeout=settings.HEALTH_CHECK_TIMEOUT
                )
            except asyncio.TimeoutError:
                results[name] = {
                    "status": HealthStatus.UNHEALTHY.value,
                    "message": "Health check timeout",
                }
            except Exception as e:
                results[name] = {
                    "status": HealthStatus.UNHEALTHY.value,
                    "error": str(e),
                    "message": "Health check error",
                }
        
        # Determine overall status
        statuses = [r["status"] for r in results.values()]
        
        if all(s == HealthStatus.HEALTHY.value for s in statuses):
            overall = HealthStatus.HEALTHY.value
        elif HealthStatus.UNHEALTHY.value in statuses:
            overall = HealthStatus.DEGRADED.value if statuses.count(HealthStatus.UNHEALTHY.value) < len(statuses) else HealthStatus.UNHEALTHY.value
        else:
            overall = HealthStatus.DEGRADED.value
        
        return {
            "status": overall,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": settings.VERSION,
            "environment": settings.ENVIRONMENT,
            "uptime_seconds": (datetime.now(timezone.utc) - self.start_time).total_seconds(),
            "checks": results,
        }
    
    async def check_liveness(self) -> Dict:
        """Simple liveness check."""
        return {
            "status": HealthStatus.HEALTHY.value,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    
    async def check_readiness(self) -> Dict:
        """Readiness check - verify critical dependencies."""
        db_check = await self.check_supabase()
        
        if db_check["status"] == HealthStatus.HEALTHY.value:
            return {
                "status": HealthStatus.HEALTHY.value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": "Ready to accept traffic",
            }
        else:
            return {
                "status": HealthStatus.UNHEALTHY.value,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "message": "Database unavailable",
            }


# Global health check instance
health_checker = HealthCheck()
