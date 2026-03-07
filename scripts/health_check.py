#!/usr/bin/env python3
"""
Health Check Script for App Marketplace
Comprehensive system health monitoring
"""

import os
import sys
import asyncio
import time
import json
from datetime import datetime
from typing import Dict, Any, List
from dataclasses import dataclass, asdict

import httpx


@dataclass
class HealthResult:
    name: str
    status: str  # healthy, degraded, unhealthy
    response_time_ms: float
    message: str
    details: Dict[str, Any] = None
    
    def __post_init__(self):
        if self.details is None:
            self.details = {}


class HealthChecker:
    """Comprehensive health checker"""
    
    def __init__(self, base_url: str = None):
        self.base_url = base_url or os.getenv('API_URL', 'http://localhost:8000')
        self.results: List[HealthResult] = []
        self.start_time = time.time()
    
    async def check_api_health(self) -> HealthResult:
        """Check API health endpoint"""
        start = time.time()
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/health",
                    timeout=10.0
                )
                response_time = (time.time() - start) * 1000
                
                if response.status_code == 200:
                    data = response.json()
                    status = data.get('status', 'unknown')
                    return HealthResult(
                        name='API Health',
                        status='healthy' if status == 'healthy' else 'degraded',
                        response_time_ms=response_time,
                        message=f"API is {status}",
                        details=data
                    )
                else:
                    return HealthResult(
                        name='API Health',
                        status='unhealthy',
                        response_time_ms=response_time,
                        message=f"HTTP {response.status_code}",
                        details={'status_code': response.status_code}
                    )
        except Exception as e:
            return HealthResult(
                name='API Health',
                status='unhealthy',
                response_time_ms=(time.time() - start) * 1000,
                message=str(e),
                details={'error': str(e)}
            )
    
    async def check_database(self) -> HealthResult:
        """Check database connectivity"""
        start = time.time()
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/health/detailed",
                    timeout=10.0
                )
                response_time = (time.time() - start) * 1000
                
                if response.status_code == 200:
                    data = response.json()
                    checks = data.get('checks', {})
                    db_check = checks.get('database', {})
                    
                    status = db_check.get('status', 'unknown')
                    return HealthResult(
                        name='Database',
                        status='healthy' if status == 'healthy' else 'unhealthy',
                        response_time_ms=response_time,
                        message=f"Database is {status}",
                        details=db_check
                    )
                else:
                    return HealthResult(
                        name='Database',
                        status='unhealthy',
                        response_time_ms=response_time,
                        message="Failed to get health details",
                        details={}
                    )
        except Exception as e:
            return HealthResult(
                name='Database',
                status='unhealthy',
                response_time_ms=(time.time() - start) * 1000,
                message=str(e),
                details={'error': str(e)}
            )
    
    async def check_redis(self) -> HealthResult:
        """Check Redis connectivity"""
        start = time.time()
        try:
            async with httpx.AsyncClient() as client:
                response = await client.get(
                    f"{self.base_url}/health/detailed",
                    timeout=10.0
                )
                response_time = (time.time() - start) * 1000
                
                if response.status_code == 200:
                    data = response.json()
                    checks = data.get('checks', {})
                    redis_check = checks.get('redis', {})
                    
                    if redis_check:
                        status = redis_check.get('status', 'unknown')
                        return HealthResult(
                            name='Redis',
                            status='healthy' if status == 'healthy' else 'degraded',
                            response_time_ms=response_time,
                            message=f"Redis is {status}",
                            details=redis_check
                        )
                    else:
                        return HealthResult(
                            name='Redis',
                            status='healthy',
                            response_time_ms=response_time,
                            message="Redis check not available (may not be configured)",
                            details={}
                        )
                else:
                    return HealthResult(
                        name='Redis',
                        status='unhealthy',
                        response_time_ms=response_time,
                        message="Failed to get health details",
                        details={}
                    )
        except Exception as e:
            return HealthResult(
                name='Redis',
                status='unhealthy',
                response_time_ms=(time.time() - start) * 1000,
                message=str(e),
                details={'error': str(e)}
            )
    
    async def check_endpoints(self) -> List[HealthResult]:
        """Check critical API endpoints"""
        endpoints = [
            ('GET /marketplace/apps', '/marketplace/apps'),
            ('GET /marketplace/categories', '/marketplace/categories'),
            ('GET /marketplace/featured', '/marketplace/featured'),
        ]
        
        results = []
        for name, path in endpoints:
            start = time.time()
            try:
                async with httpx.AsyncClient() as client:
                    response = await client.get(
                        f"{self.base_url}{path}",
                        timeout=10.0
                    )
                    response_time = (time.time() - start) * 1000
                    
                    status = 'healthy' if response.status_code == 200 else 'degraded'
                    results.append(HealthResult(
                        name=name,
                        status=status,
                        response_time_ms=response_time,
                        message=f"HTTP {response.status_code}",
                        details={'status_code': response.status_code}
                    ))
            except Exception as e:
                results.append(HealthResult(
                    name=name,
                    status='unhealthy',
                    response_time_ms=(time.time() - start) * 1000,
                    message=str(e),
                    details={'error': str(e)}
                ))
        
        return results
    
    async def run_all_checks(self) -> Dict[str, Any]:
        """Run all health checks"""
        print("Running health checks...\n")
        
        # Run checks concurrently
        results = await asyncio.gather(
            self.check_api_health(),
            self.check_database(),
            self.check_redis(),
        )
        
        self.results.extend(results)
        
        # Run endpoint checks
        endpoint_results = await self.check_endpoints()
        self.results.extend(endpoint_results)
        
        # Calculate overall status
        statuses = [r.status for r in self.results]
        if 'unhealthy' in statuses:
            overall_status = 'unhealthy'
        elif 'degraded' in statuses:
            overall_status = 'degraded'
        else:
            overall_status = 'healthy'
        
        total_time = (time.time() - self.start_time) * 1000
        
        return {
            'timestamp': datetime.utcnow().isoformat(),
            'status': overall_status,
            'total_checks': len(self.results),
            'total_time_ms': round(total_time, 2),
            'checks': [asdict(r) for r in self.results]
        }
    
    def print_report(self, report: Dict[str, Any]) -> None:
        """Print formatted health report"""
        print(f"Health Check Report - {report['timestamp']}")
        print(f"Overall Status: {report['status'].upper()}")
        print(f"Total Time: {report['total_time_ms']}ms")
        print(f"Checks: {report['total_checks']}")
        print("\n" + "="*60)
        
        for check in report['checks']:
            status_icon = {
                'healthy': '✓',
                'degraded': '⚠',
                'unhealthy': '✗'
            }.get(check['status'], '?')
            
            print(f"\n{status_icon} {check['name']}")
            print(f"   Status: {check['status']}")
            print(f"   Response: {check['response_time_ms']:.2f}ms")
            print(f"   Message: {check['message']}")


async def main():
    import argparse
    
    parser = argparse.ArgumentParser(description='Health check tool')
    parser.add_argument('--url', help='Base URL to check', default=None)
    parser.add_argument('--json', action='store_true', help='Output as JSON')
    parser.add_argument('--fail-on-degraded', action='store_true', help='Exit with error on degraded status')
    
    args = parser.parse_args()
    
    checker = HealthChecker(base_url=args.url)
    report = await checker.run_all_checks()
    
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        checker.print_report(report)
    
    # Exit with error if unhealthy
    if report['status'] == 'unhealthy' or (args.fail_on_degraded and report['status'] == 'degraded'):
        sys.exit(1)


if __name__ == '__main__':
    asyncio.run(main())
