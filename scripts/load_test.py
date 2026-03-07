#!/usr/bin/env python3
"""
Load Testing Script for App Marketplace
Simulates traffic patterns and measures performance
"""

import os
import sys
import asyncio
import time
import statistics
from concurrent.futures import ThreadPoolExecutor
from typing import List, Dict, Any
from dataclasses import dataclass
import argparse

import httpx


@dataclass
class LoadTestResult:
    endpoint: str
    requests: int
    successful: int
    failed: int
    total_time: float
    min_time: float
    max_time: float
    avg_time: float
    p50: float
    p95: float
    p99: float
    rps: float


class LoadTester:
    """Load testing tool"""
    
    def __init__(self, base_url: str, concurrent_users: int = 10):
        self.base_url = base_url
        self.concurrent_users = concurrent_users
        self.results: List[Dict[str, Any]] = []
    
    async def make_request(
        self,
        client: httpx.AsyncClient,
        endpoint: str,
        method: str = 'GET'
    ) -> Dict[str, Any]:
        """Make a single request and record metrics"""
        start = time.time()
        url = f"{self.base_url}{endpoint}"
        
        try:
            response = await client.request(method, url, timeout=30.0)
            elapsed = time.time() - start
            
            return {
                'endpoint': endpoint,
                'status_code': response.status_code,
                'success': 200 <= response.status_code < 300,
                'response_time': elapsed,
                'error': None
            }
        except Exception as e:
            elapsed = time.time() - start
            return {
                'endpoint': endpoint,
                'status_code': 0,
                'success': False,
                'response_time': elapsed,
                'error': str(e)
            }
    
    async def run_endpoint_test(
        self,
        endpoint: str,
        total_requests: int,
        method: str = 'GET'
    ) -> LoadTestResult:
        """Run load test for a single endpoint"""
        print(f"\nTesting {endpoint} ({total_requests} requests, {self.concurrent_users} concurrent)...")
        
        semaphore = asyncio.Semaphore(self.concurrent_users)
        
        async def bounded_request(client):
            async with semaphore:
                return await self.make_request(client, endpoint, method)
        
        limits = httpx.Limits(max_connections=100, max_keepalive_connections=20)
        async with httpx.AsyncClient(limits=limits) as client:
            start_time = time.time()
            
            # Run all requests
            tasks = [bounded_request(client) for _ in range(total_requests)]
            results = await asyncio.gather(*tasks)
            
            total_time = time.time() - start_time
        
        # Calculate metrics
        response_times = [r['response_time'] for r in results]
        successful = sum(1 for r in results if r['success'])
        failed = len(results) - successful
        
        sorted_times = sorted(response_times)
        n = len(sorted_times)
        
        return LoadTestResult(
            endpoint=endpoint,
            requests=total_requests,
            successful=successful,
            failed=failed,
            total_time=total_time,
            min_time=min(response_times) * 1000,
            max_time=max(response_times) * 1000,
            avg_time=statistics.mean(response_times) * 1000,
            p50=sorted_times[n // 2] * 1000 if n > 0 else 0,
            p95=sorted_times[int(n * 0.95)] * 1000 if n > 0 else 0,
            p99=sorted_times[int(n * 0.99)] * 1000 if n > 0 else 0,
            rps=total_requests / total_time
        )
    
    def print_result(self, result: LoadTestResult) -> None:
        """Print test result"""
        success_rate = (result.successful / result.requests) * 100
        
        print(f"  Results for {result.endpoint}:")
        print(f"    Success Rate: {success_rate:.1f}% ({result.successful}/{result.requests})")
        print(f"    Total Time: {result.total_time:.2f}s")
        print(f"    RPS: {result.rps:.2f}")
        print(f"    Response Times (ms):")
        print(f"      Min: {result.min_time:.2f}")
        print(f"      Avg: {result.avg_time:.2f}")
        print(f"      Max: {result.max_time:.2f}")
        print(f"      P50: {result.p50:.2f}")
        print(f"      P95: {result.p95:.2f}")
        print(f"      P99: {result.p99:.2f}")
    
    async def run_full_test(self, requests_per_endpoint: int = 100) -> None:
        """Run full load test suite"""
        endpoints = [
            '/health',
            '/marketplace/apps',
            '/marketplace/categories',
            '/marketplace/featured',
        ]
        
        print(f"Load Test Configuration:")
        print(f"  Base URL: {self.base_url}")
        print(f"  Concurrent Users: {self.concurrent_users}")
        print(f"  Requests per Endpoint: {requests_per_endpoint}")
        print("="*60)
        
        results = []
        for endpoint in endpoints:
            result = await self.run_endpoint_test(endpoint, requests_per_endpoint)
            results.append(result)
            self.print_result(result)
        
        # Summary
        print("\n" + "="*60)
        print("SUMMARY")
        print("="*60)
        
        total_requests = sum(r.requests for r in results)
        total_successful = sum(r.successful for r in results)
        total_time = sum(r.total_time for r in results)
        avg_rps = statistics.mean(r.rps for r in results)
        
        print(f"Total Requests: {total_requests}")
        print(f"Successful: {total_successful} ({total_successful/total_requests*100:.1f}%)")
        print(f"Failed: {total_requests - total_successful}")
        print(f"Average RPS: {avg_rps:.2f}")
        print(f"Total Duration: {total_time:.2f}s")


def main():
    parser = argparse.ArgumentParser(description='Load testing tool')
    parser.add_argument('--url', default=os.getenv('API_URL', 'http://localhost:8000'),
                        help='Base URL to test')
    parser.add_argument('--users', type=int, default=10,
                        help='Number of concurrent users')
    parser.add_argument('--requests', type=int, default=100,
                        help='Requests per endpoint')
    
    args = parser.parse_args()
    
    tester = LoadTester(args.url, args.users)
    asyncio.run(tester.run_full_test(args.requests))


if __name__ == '__main__':
    main()
