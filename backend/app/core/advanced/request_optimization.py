"""
Request Optimization Utilities
Implements connection pooling, keep-alive, and request coalescing
"""

import asyncio
import time
from typing import Dict, Any, Optional, Callable, Awaitable
from dataclasses import dataclass, field
from collections import defaultdict
import hashlib
import json


@dataclass
class PendingRequest:
    """Represents a pending request for coalescing"""
    future: asyncio.Future
    timestamp: float = field(default_factory=time.time)
    subscribers: int = 1


class RequestCoalescer:
    """
    Coalesces identical concurrent requests to reduce backend load.
    
    If multiple requests for the same resource arrive simultaneously,
    only one request is made to the backend and all callers receive
    the same response.
    """
    
    def __init__(self, ttl: float = 5.0):
        self.ttl = ttl
        self._pending: Dict[str, PendingRequest] = {}
        self._lock = asyncio.Lock()
    
    def _generate_key(self, func_name: str, args: tuple, kwargs: dict) -> str:
        """Generate a unique key for the request"""
        key_data = {
            'func': func_name,
            'args': args,
            'kwargs': kwargs
        }
        key_str = json.dumps(key_data, sort_keys=True, default=str)
        return hashlib.sha256(key_str.encode()).hexdigest()
    
    async def execute(
        self,
        func: Callable[..., Awaitable[Any]],
        *args,
        **kwargs
    ) -> Any:
        """Execute a function with request coalescing"""
        key = self._generate_key(func.__name__, args, kwargs)
        
        async with self._lock:
            # Check if there's already a pending request
            if key in self._pending:
                pending = self._pending[key]
                
                # Check if it's still valid
                if time.time() - pending.timestamp < self.ttl:
                    pending.subscribers += 1
                    print(f"[Coalescer] Joining existing request: {func.__name__} ({pending.subscribers} subscribers)")
                    
                    # Wait for the existing request to complete
                    async with self._lock:
                        pass  # Release lock while waiting
                    try:
                        return await pending.future
                    except Exception:
                        # If the pending request failed, we'll retry
                        pass
                else:
                    # Expired, remove it
                    del self._pending[key]
            
            # Create a new pending request
            future = asyncio.Future()
            self._pending[key] = PendingRequest(future=future)
        
        try:
            # Execute the function
            result = await func(*args, **kwargs)
            
            # Complete the future
            if not future.done():
                future.set_result(result)
            
            return result
            
        except Exception as e:
            # Fail the future
            if not future.done():
                future.set_exception(e)
            raise
            
        finally:
            # Clean up after a delay to allow late subscribers
            await asyncio.sleep(0.1)
            async with self._lock:
                if key in self._pending and self._pending[key].future.done():
                    del self._pending[key]


class ConnectionPoolOptimizer:
    """
    Optimizes HTTP connection pooling for external API calls
    """
    
    def __init__(self):
        self._pools: Dict[str, Any] = {}
        self._stats: Dict[str, Dict[str, int]] = defaultdict(lambda: {
            'requests': 0,
            'reused': 0,
            'new': 0
        })
    
    def get_pool_config(self, host: str) -> Dict[str, Any]:
        """Get optimized connection pool configuration"""
        return {
            'limits': {
                'max_connections': 100,
                'max_keepalive_connections': 20,
                'keepalive_expiry': 30.0,  # seconds
            },
            'retries': 3,
            'timeout': 30.0,
        }
    
    def record_connection(self, host: str, reused: bool = False) -> None:
        """Record connection statistics"""
        self._stats[host]['requests'] += 1
        if reused:
            self._stats[host]['reused'] += 1
        else:
            self._stats[host]['new'] += 1
    
    def get_stats(self, host: Optional[str] = None) -> Dict[str, Any]:
        """Get connection statistics"""
        if host:
            stats = self._stats[host].copy()
            total = stats['requests']
            stats['reuse_rate'] = (stats['reused'] / total * 100) if total > 0 else 0
            return stats
        
        # Aggregate all hosts
        total_requests = sum(s['requests'] for s in self._stats.values())
        total_reused = sum(s['reused'] for s in self._stats.values())
        
        return {
            'total_requests': total_requests,
            'total_reused': total_reused,
            'overall_reuse_rate': (total_reused / total_requests * 100) if total_requests > 0 else 0,
            'hosts': {host: self.get_stats(host) for host in self._stats.keys()}
        }


class RequestBatcher:
    """
    Batches multiple small requests into a single larger request
    Useful for GraphQL-style batching or bulk API operations
    """
    
    def __init__(
        self,
        batch_size: int = 10,
        batch_timeout: float = 0.05,  # 50ms
        max_batch_size: int = 1000
    ):
        self.batch_size = batch_size
        self.batch_timeout = batch_timeout
        self.max_batch_size = max_batch_size
        
        self._queue: asyncio.Queue = asyncio.Queue()
        self._results: Dict[str, asyncio.Future] = {}
        self._batch_task: Optional[asyncio.Task] = None
        self._lock = asyncio.Lock()
    
    async def submit(self, item: Any) -> Any:
        """Submit an item to be processed in a batch"""
        request_id = hashlib.sha256(
            f"{time.time()}-{id(item)}".encode()
        ).hexdigest()[:16]
        
        future = asyncio.Future()
        
        async with self._lock:
            self._results[request_id] = future
            await self._queue.put((request_id, item))
            
            # Start batch processor if not running
            if self._batch_task is None or self._batch_task.done():
                self._batch_task = asyncio.create_task(self._process_batches())
        
        try:
            return await asyncio.wait_for(future, timeout=30.0)
        except asyncio.TimeoutError:
            async with self._lock:
                self._results.pop(request_id, None)
            raise
    
    async def _process_batches(self) -> None:
        """Process batches of requests"""
        while True:
            batch = []
            deadline = time.time() + self.batch_timeout
            
            # Collect items for batch
            while len(batch) < self.batch_size:
                timeout = max(0, deadline - time.time())
                try:
                    item = await asyncio.wait_for(
                        self._queue.get(),
                        timeout=timeout if batch else None
                    )
                    batch.append(item)
                except asyncio.TimeoutError:
                    break
                except asyncio.CancelledError:
                    # Return unprocessed items
                    for request_id, _ in batch:
                        future = self._results.pop(request_id, None)
                        if future and not future.done():
                            future.cancel()
                    return
            
            if batch:
                await self._execute_batch(batch)
    
    async def _execute_batch(self, batch: list) -> None:
        """Execute a batch - override this method"""
        # Default implementation just returns items as-is
        for request_id, item in batch:
            future = self._results.pop(request_id, None)
            if future and not future.done():
                future.set_result(item)
    
    async def close(self) -> None:
        """Close the batcher and cancel pending requests"""
        if self._batch_task and not self._batch_task.done():
            self._batch_task.cancel()
            try:
                await self._batch_task
            except asyncio.CancelledError:
                pass


class ResponseCompressor:
    """
    Intelligent response compression based on content type and size
    """
    
    # Minimum size to compress (bytes)
    MIN_COMPRESS_SIZE = 1024  # 1KB
    
    # Content types that benefit from compression
    COMPRESSIBLE_TYPES = {
        'application/json',
        'application/xml',
        'text/html',
        'text/css',
        'text/javascript',
        'application/javascript',
        'text/plain',
        'text/xml',
        'application/rss+xml',
        'application/atom+xml',
        'image/svg+xml',
    }
    
    def should_compress(
        self,
        content_type: str,
        content_length: Optional[int] = None
    ) -> bool:
        """Determine if response should be compressed"""
        # Check content type
        base_type = content_type.split(';')[0].strip().lower()
        
        if base_type not in self.COMPRESSIBLE_TYPES:
            return False
        
        # Check size
        if content_length is not None and content_length < self.MIN_COMPRESS_SIZE:
            return False
        
        return True
    
    def get_compression_stats(self, original_size: int, compressed_size: int) -> Dict[str, Any]:
        """Calculate compression statistics"""
        savings = original_size - compressed_size
        ratio = (savings / original_size * 100) if original_size > 0 else 0
        
        return {
            'original_size': original_size,
            'compressed_size': compressed_size,
            'savings_bytes': savings,
            'savings_percent': round(ratio, 2),
        }


# Global instances
request_coalescer = RequestCoalescer()
connection_pool_optimizer = ConnectionPoolOptimizer()
response_compressor = ResponseCompressor()
