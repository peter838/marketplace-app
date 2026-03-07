"""
Enhanced Webhook Delivery System

Provides reliable webhook delivery with:
- Exponential backoff retry
- Dead letter queue
- Delivery tracking
- Endpoint health monitoring
- Request signing
"""
import asyncio
import hashlib
import hmac
import json
import secrets
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, Set
import httpx

from app.core.logging import get_logger

logger = get_logger(__name__)


class DeliveryStatus(str, Enum):
    """Status of a webhook delivery attempt."""
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    RETRYING = "retrying"
    EXHAUSTED = "exhausted"  # All retries failed


class EndpointHealth(str, Enum):
    """Health status of a webhook endpoint."""
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    DISABLED = "disabled"


@dataclass
class WebhookEndpoint:
    """A webhook endpoint configuration."""
    endpoint_id: str
    url: str
    events: List[str]
    secret: str
    is_active: bool = True
    health_status: EndpointHealth = EndpointHealth.HEALTHY
    created_at: datetime = field(default_factory=datetime.utcnow)
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    # Health tracking
    success_count: int = 0
    failure_count: int = 0
    last_success_at: Optional[datetime] = None
    last_failure_at: Optional[datetime] = None
    average_response_time_ms: float = 0.0
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "endpoint_id": self.endpoint_id,
            "url": self.url,
            "events": self.events,
            "is_active": self.is_active,
            "health_status": self.health_status.value,
            "created_at": self.created_at.isoformat(),
            "success_count": self.success_count,
            "failure_count": self.failure_count,
            "last_success_at": self.last_success_at.isoformat() if self.last_success_at else None,
            "last_failure_at": self.last_failure_at.isoformat() if self.last_failure_at else None,
            "average_response_time_ms": round(self.average_response_time_ms, 2),
        }


@dataclass
class DeliveryAttempt:
    """A single delivery attempt."""
    attempt_id: str
    delivery_id: str
    endpoint_id: str
    event_type: str
    payload: Dict[str, Any]
    status: DeliveryStatus
    attempt_number: int
    created_at: datetime = field(default_factory=datetime.utcnow)
    completed_at: Optional[datetime] = None
    response_status: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None
    response_time_ms: Optional[float] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "attempt_id": self.attempt_id,
            "delivery_id": self.delivery_id,
            "endpoint_id": self.endpoint_id,
            "event_type": self.event_type,
            "status": self.status.value,
            "attempt_number": self.attempt_number,
            "created_at": self.created_at.isoformat(),
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "response_status": self.response_status,
            "error_message": self.error_message,
            "response_time_ms": self.response_time_ms,
        }


@dataclass
class WebhookDelivery:
    """A webhook delivery job."""
    delivery_id: str
    endpoint_id: str
    event_type: str
    payload: Dict[str, Any]
    status: DeliveryStatus
    attempts: List[DeliveryAttempt] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_for: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "delivery_id": self.delivery_id,
            "endpoint_id": self.endpoint_id,
            "event_type": self.event_type,
            "status": self.status.value,
            "attempt_count": len(self.attempts),
            "created_at": self.created_at.isoformat(),
            "scheduled_for": self.scheduled_for.isoformat() if self.scheduled_for else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
        }


class WebhookDeliverySystem:
    """
    Enhanced webhook delivery system with reliability features.
    
    Features:
    - Exponential backoff retry
    - Circuit breaker pattern per endpoint
    - Dead letter queue for failed deliveries
    - Delivery tracking and analytics
    - Endpoint health monitoring
    - Request signing with HMAC
    """
    
    # Retry configuration
    MAX_RETRIES = 5
    RETRY_DELAYS = [1, 5, 15, 60, 300]  # seconds
    TIMEOUT_SECONDS = 30
    
    # Health thresholds
    HEALTHY_THRESHOLD = 0.95  # 95% success rate
    DEGRADED_THRESHOLD = 0.80  # 80% success rate
    HEALTH_WINDOW_HOURS = 24
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._endpoints: Dict[str, WebhookEndpoint] = {}
        self._deliveries: Dict[str, WebhookDelivery] = {}
        self._dead_letter_queue: List[WebhookDelivery] = []
        self._client: Optional[httpx.AsyncClient] = None
        self._event_handlers: Dict[str, List[Callable]] = {}
        self._running = False
        self._delivery_queue: asyncio.Queue = asyncio.Queue()
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.TIMEOUT_SECONDS,
                follow_redirects=False,
                http2=True,
            )
        return self._client
    
    def register_endpoint(
        self,
        url: str,
        events: List[str],
        metadata: Optional[Dict[str, Any]] = None,
    ) -> WebhookEndpoint:
        """
        Register a new webhook endpoint.
        
        Returns:
            WebhookEndpoint with generated secret
        """
        endpoint_id = secrets.token_urlsafe(16)
        secret = secrets.token_urlsafe(32)
        
        endpoint = WebhookEndpoint(
            endpoint_id=endpoint_id,
            url=url,
            events=events,
            secret=secret,
            metadata=metadata or {},
        )
        
        self._endpoints[endpoint_id] = endpoint
        
        logger.info(
            "Webhook endpoint registered",
            endpoint_id=endpoint_id,
            url=url,
            events=events,
        )
        
        return endpoint
    
    def unregister_endpoint(self, endpoint_id: str) -> bool:
        """Unregister a webhook endpoint."""
        if endpoint_id in self._endpoints:
            endpoint = self._endpoints[endpoint_id]
            endpoint.is_active = False
            endpoint.health_status = EndpointHealth.DISABLED
            
            logger.info("Webhook endpoint unregistered", endpoint_id=endpoint_id)
            return True
        return False
    
    async def send_event(
        self,
        event_type: str,
        payload: Dict[str, Any],
        endpoint_id: Optional[str] = None,
    ) -> List[WebhookDelivery]:
        """
        Send an event to webhook endpoints.
        
        Args:
            event_type: Type of event
            payload: Event data
            endpoint_id: Optional specific endpoint (None = all matching)
            
        Returns:
            List of delivery records
        """
        deliveries = []
        
        # Find matching endpoints
        if endpoint_id:
            endpoint = self._endpoints.get(endpoint_id)
            endpoints = [endpoint] if endpoint and event_type in endpoint.events else []
        else:
            endpoints = [
                ep for ep in self._endpoints.values()
                if event_type in ep.events and ep.is_active
            ]
        
        # Create delivery jobs
        for endpoint in endpoints:
            delivery_id = secrets.token_urlsafe(16)
            
            delivery = WebhookDelivery(
                delivery_id=delivery_id,
                endpoint_id=endpoint.endpoint_id,
                event_type=event_type,
                payload=payload,
                status=DeliveryStatus.PENDING,
            )
            
            self._deliveries[delivery_id] = delivery
            await self._delivery_queue.put(delivery)
            deliveries.append(delivery)
        
        logger.info(
            "Event queued for delivery",
            event_type=event_type,
            endpoint_count=len(endpoints),
        )
        
        return deliveries
    
    async def start(self) -> None:
        """Start the delivery worker."""
        self._running = True
        
        while self._running:
            try:
                delivery = await asyncio.wait_for(
                    self._delivery_queue.get(),
                    timeout=1.0
                )
                await self._process_delivery(delivery)
            except asyncio.TimeoutError:
                continue
            except Exception as e:
                logger.error("Delivery worker error", error=str(e))
    
    def stop(self) -> None:
        """Stop the delivery worker."""
        self._running = False
    
    async def _process_delivery(self, delivery: WebhookDelivery) -> None:
        """Process a delivery job."""
        endpoint = self._endpoints.get(delivery.endpoint_id)
        if not endpoint:
            logger.error("Endpoint not found", endpoint_id=delivery.endpoint_id)
            return
        
        if not endpoint.is_active:
            delivery.status = DeliveryStatus.FAILED
            return
        
        # Check endpoint health
        if endpoint.health_status == EndpointHealth.UNHEALTHY:
            # Still try but with lower expectations
            pass
        
        # Attempt delivery with retries
        for attempt_num in range(1, self.MAX_RETRIES + 1):
            attempt = await self._attempt_delivery(
                delivery, endpoint, attempt_num
            )
            
            delivery.attempts.append(attempt)
            
            if attempt.status == DeliveryStatus.DELIVERED:
                delivery.status = DeliveryStatus.DELIVERED
                delivery.completed_at = datetime.utcnow()
                await self._update_endpoint_health(endpoint, attempt, success=True)
                
                logger.info(
                    "Webhook delivered",
                    delivery_id=delivery.delivery_id,
                    endpoint_id=endpoint.endpoint_id,
                    attempts=attempt_num,
                )
                return
            
            # Check if we should retry
            if attempt_num < self.MAX_RETRIES:
                if self._should_retry(attempt):
                    delivery.status = DeliveryStatus.RETRYING
                    delay = self.RETRY_DELAYS[min(attempt_num - 1, len(self.RETRY_DELAYS) - 1)]
                    await asyncio.sleep(delay)
                else:
                    break
        
        # All retries exhausted
        delivery.status = DeliveryStatus.EXHAUSTED
        await self._update_endpoint_health(endpoint, attempt, success=False)
        
        # Add to dead letter queue
        self._dead_letter_queue.append(delivery)
        
        logger.error(
            "Webhook delivery exhausted all retries",
            delivery_id=delivery.delivery_id,
            endpoint_id=endpoint.endpoint_id,
            attempts=len(delivery.attempts),
        )
    
    async def _attempt_delivery(
        self,
        delivery: WebhookDelivery,
        endpoint: WebhookEndpoint,
        attempt_number: int,
    ) -> DeliveryAttempt:
        """Attempt to deliver a webhook."""
        attempt_id = secrets.token_urlsafe(16)
        
        attempt = DeliveryAttempt(
            attempt_id=attempt_id,
            delivery_id=delivery.delivery_id,
            endpoint_id=endpoint.endpoint_id,
            event_type=delivery.event_type,
            payload=delivery.payload,
            status=DeliveryStatus.PENDING,
            attempt_number=attempt_number,
        )
        
        # Build payload
        webhook_payload = {
            "id": delivery.delivery_id,
            "event": delivery.event_type,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "attempt": attempt_number,
            "data": delivery.payload,
        }
        
        payload_str = json.dumps(webhook_payload, separators=(",", ":"))
        
        # Sign payload
        signature = self._sign_payload(payload_str, endpoint.secret)
        
        # Send request
        start_time = datetime.utcnow()
        
        try:
            client = await self._get_client()
            response = await client.post(
                endpoint.url,
                content=payload_str,
                headers={
                    "Content-Type": "application/json",
                    "X-Webhook-Signature": signature,
                    "X-Webhook-Event": delivery.event_type,
                    "X-Webhook-ID": delivery.delivery_id,
                    "X-Webhook-Attempt": str(attempt_number),
                    "User-Agent": "SourceSage-Webhook/2.0",
                },
            )
            
            end_time = datetime.utcnow()
            response_time = (end_time - start_time).total_seconds() * 1000
            
            attempt.completed_at = end_time
            attempt.response_status = response.status_code
            attempt.response_body = response.text[:1000]
            attempt.response_time_ms = response_time
            
            # Success: 2xx status codes
            if 200 <= response.status_code < 300:
                attempt.status = DeliveryStatus.DELIVERED
            else:
                attempt.status = DeliveryStatus.FAILED
                attempt.error_message = f"HTTP {response.status_code}"
            
        except httpx.TimeoutException:
            attempt.status = DeliveryStatus.FAILED
            attempt.error_message = "Request timeout"
            attempt.completed_at = datetime.utcnow()
        except httpx.ConnectError as e:
            attempt.status = DeliveryStatus.FAILED
            attempt.error_message = f"Connection error: {str(e)}"
            attempt.completed_at = datetime.utcnow()
        except Exception as e:
            attempt.status = DeliveryStatus.FAILED
            attempt.error_message = str(e)[:500]
            attempt.completed_at = datetime.utcnow()
        
        return attempt
    
    def _sign_payload(self, payload: str, secret: str) -> str:
        """Sign payload with HMAC-SHA256."""
        timestamp = int(datetime.utcnow().timestamp())
        signed_payload = f"{timestamp}.{payload}"
        signature = hmac.new(
            secret.encode(),
            signed_payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"t={timestamp},v1={signature}"
    
    def _should_retry(self, attempt: DeliveryAttempt) -> bool:
        """Determine if delivery should be retried."""
        # Don't retry client errors (4xx) except 408, 429
        if attempt.response_status:
            if 400 <= attempt.response_status < 500:
                if attempt.response_status not in (408, 429):
                    return False
        
        return True
    
    async def _update_endpoint_health(
        self,
        endpoint: WebhookEndpoint,
        attempt: DeliveryAttempt,
        success: bool,
    ) -> None:
        """Update endpoint health based on delivery result."""
        if success:
            endpoint.success_count += 1
            endpoint.last_success_at = datetime.utcnow()
        else:
            endpoint.failure_count += 1
            endpoint.last_failure_at = datetime.utcnow()
        
        # Update average response time
        if attempt.response_time_ms:
            if endpoint.average_response_time_ms == 0:
                endpoint.average_response_time_ms = attempt.response_time_ms
            else:
                # Exponential moving average
                endpoint.average_response_time_ms = (
                    0.7 * endpoint.average_response_time_ms +
                    0.3 * attempt.response_time_ms
                )
        
        # Calculate health status
        total = endpoint.success_count + endpoint.failure_count
        if total >= 10:
            success_rate = endpoint.success_count / total
            
            if success_rate >= self.HEALTHY_THRESHOLD:
                endpoint.health_status = EndpointHealth.HEALTHY
            elif success_rate >= self.DEGRADED_THRESHOLD:
                endpoint.health_status = EndpointHealth.DEGRADED
            else:
                endpoint.health_status = EndpointHealth.UNHEALTHY
    
    def get_endpoint_health(self, endpoint_id: str) -> Optional[Dict[str, Any]]:
        """Get health status for an endpoint."""
        endpoint = self._endpoints.get(endpoint_id)
        if not endpoint:
            return None
        
        total = endpoint.success_count + endpoint.failure_count
        success_rate = endpoint.success_count / total if total > 0 else 1.0
        
        return {
            "endpoint_id": endpoint_id,
            "health_status": endpoint.health_status.value,
            "success_rate": round(success_rate, 4),
            "total_requests": total,
            "average_response_time_ms": round(endpoint.average_response_time_ms, 2),
            "last_success_at": endpoint.last_success_at.isoformat() if endpoint.last_success_at else None,
            "last_failure_at": endpoint.last_failure_at.isoformat() if endpoint.last_failure_at else None,
        }
    
    def get_delivery_status(self, delivery_id: str) -> Optional[Dict[str, Any]]:
        """Get status of a delivery."""
        delivery = self._deliveries.get(delivery_id)
        if not delivery:
            return None
        
        return {
            **delivery.to_dict(),
            "attempts": [a.to_dict() for a in delivery.attempts],
        }
    
    def get_dead_letter_queue(self) -> List[Dict[str, Any]]:
        """Get failed deliveries from dead letter queue."""
        return [d.to_dict() for d in self._dead_letter_queue]
    
    async def retry_dead_letter(self, delivery_id: str) -> bool:
        """Retry a delivery from the dead letter queue."""
        for delivery in self._dead_letter_queue:
            if delivery.delivery_id == delivery_id:
                # Reset status and re-queue
                delivery.status = DeliveryStatus.PENDING
                delivery.attempts = []
                await self._delivery_queue.put(delivery)
                self._dead_letter_queue.remove(delivery)
                
                logger.info("Dead letter delivery retried", delivery_id=delivery_id)
                return True
        
        return False
    
    async def close(self) -> None:
        """Close HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()


# Global instance
webhook_delivery_system = WebhookDeliverySystem()
