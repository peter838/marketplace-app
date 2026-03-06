"""
Webhook system for third-party integrations.
Supports event subscriptions, retry logic, and signature verification.
"""
import hmac
import hashlib
import json
import secrets
import asyncio
from typing import Dict, Any, Optional, List, Callable
from dataclasses import dataclass
from datetime import datetime
from enum import Enum
import httpx

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class WebhookEvent(str, Enum):
    """Available webhook events."""
    # App lifecycle events
    APP_CREATED = "app.created"
    APP_UPDATED = "app.updated"
    APP_DELETED = "app.deleted"
    APP_PUBLISHED = "app.published"
    APP_UNPUBLISHED = "app.unpublished"
    
    # Installation events
    APP_INSTALLED = "app.installed"
    APP_UNINSTALLED = "app.uninstalled"
    
    # Review events
    REVIEW_CREATED = "review.created"
    REVIEW_UPDATED = "review.updated"
    
    # System events
    PING = "ping"


class WebhookStatus(str, Enum):
    """Webhook delivery status."""
    PENDING = "pending"
    DELIVERED = "delivered"
    FAILED = "failed"
    RETRYING = "retrying"


@dataclass
class WebhookSubscription:
    """Webhook subscription configuration."""
    id: str
    url: str
    events: List[WebhookEvent]
    secret: str
    active: bool = True
    created_at: Optional[datetime] = None
    metadata: Optional[Dict] = None


@dataclass
class WebhookDelivery:
    """Webhook delivery attempt record."""
    id: str
    subscription_id: str
    event: WebhookEvent
    payload: Dict[str, Any]
    status: WebhookStatus
    attempts: int = 0
    last_attempt_at: Optional[datetime] = None
    response_status: Optional[int] = None
    response_body: Optional[str] = None
    error_message: Optional[str] = None


class WebhookSigner:
    """HMAC-SHA256 webhook signature verification."""
    
    SIGNATURE_VERSION = "v1"
    
    @staticmethod
    def sign(payload: str, secret: str) -> str:
        """
        Sign a webhook payload.
        
        Args:
            payload: JSON string to sign
            secret: Webhook secret
            
        Returns:
            Signature string
        """
        timestamp = int(datetime.utcnow().timestamp())
        signed_payload = f"{timestamp}.{payload}"
        signature = hmac.new(
            secret.encode(),
            signed_payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        return f"t={timestamp},v1={signature}"
    
    @staticmethod
    def verify(signature: str, payload: str, secret: str) -> bool:
        """
        Verify a webhook signature.
        
        Args:
            signature: Signature header value
            payload: Raw request body
            secret: Webhook secret
            
        Returns:
            True if signature is valid
        """
        try:
            # Parse signature header
            parts = {}
            for part in signature.split(","):
                if "=" in part:
                    key, value = part.split("=", 1)
                    parts[key] = value
            
            timestamp = parts.get("t")
            received_sig = parts.get("v1")
            
            if not timestamp or not received_sig:
                return False
            
            # Check timestamp (reject if older than 5 minutes)
            try:
                ts = int(timestamp)
                now = int(datetime.utcnow().timestamp())
                if abs(now - ts) > 300:  # 5 minutes
                    logger.warning(f"Webhook timestamp too old: {ts}")
                    return False
            except ValueError:
                return False
            
            # Recompute signature
            signed_payload = f"{timestamp}.{payload}"
            expected_sig = hmac.new(
                secret.encode(),
                signed_payload.encode(),
                hashlib.sha256,
            ).hexdigest()
            
            # Constant-time comparison
            return hmac.compare_digest(received_sig, expected_sig)
            
        except Exception as e:
            logger.error(f"Signature verification failed: {e}")
            return False


class WebhookManager:
    """
    Manages webhook subscriptions and deliveries.
    Implements retry logic with exponential backoff.
    """
    
    MAX_RETRIES = 5
    RETRY_DELAYS = [1, 5, 15, 60, 300]  # seconds between retries
    TIMEOUT_SECONDS = 30
    
    def __init__(self):
        self._subscriptions: Dict[str, WebhookSubscription] = {}
        self._deliveries: Dict[str, WebhookDelivery] = {}
        self._event_handlers: Dict[WebhookEvent, List[Callable]] = {}
        self._client: Optional[httpx.AsyncClient] = None
    
    async def _get_client(self) -> httpx.AsyncClient:
        """Get or create HTTP client."""
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(
                timeout=self.TIMEOUT_SECONDS,
                follow_redirects=False,  # Security: don't follow redirects
            )
        return self._client
    
    def subscribe(
        self,
        url: str,
        events: List[WebhookEvent],
        metadata: Optional[Dict] = None,
    ) -> WebhookSubscription:
        """
        Create a new webhook subscription.
        
        Args:
            url: Webhook endpoint URL
            events: List of events to subscribe to
            metadata: Optional metadata
            
        Returns:
            Subscription object (includes secret - save it!)
        """
        subscription = WebhookSubscription(
            id=secrets.token_urlsafe(16),
            url=url,
            events=events,
            secret=secrets.token_urlsafe(32),
            created_at=datetime.utcnow(),
            metadata=metadata,
        )
        
        self._subscriptions[subscription.id] = subscription
        
        logger.info(
            f"Webhook subscription created",
            extra={
                "subscription_id": subscription.id,
                "url": url,
                "events": [e.value for e in events],
            }
        )
        
        return subscription
    
    def unsubscribe(self, subscription_id: str) -> bool:
        """Remove a webhook subscription."""
        if subscription_id in self._subscriptions:
            del self._subscriptions[subscription_id]
            logger.info(f"Webhook subscription removed: {subscription_id}")
            return True
        return False
    
    def get_subscription(self, subscription_id: str) -> Optional[WebhookSubscription]:
        """Get a subscription by ID."""
        return self._subscriptions.get(subscription_id)
    
    def list_subscriptions(
        self,
        event: Optional[WebhookEvent] = None,
        active_only: bool = True,
    ) -> List[WebhookSubscription]:
        """List webhook subscriptions."""
        subs = list(self._subscriptions.values())
        
        if active_only:
            subs = [s for s in subs if s.active]
        
        if event:
            subs = [s for s in subs if event in s.events]
        
        return subs
    
    async def emit(
        self,
        event: WebhookEvent,
        payload: Dict[str, Any],
        subscription_id: Optional[str] = None,
    ) -> List[WebhookDelivery]:
        """
        Emit a webhook event to all matching subscriptions.
        
        Args:
            event: Event type
            payload: Event data
            subscription_id: Optional specific subscription (None = all matching)
            
        Returns:
            List of delivery records
        """
        deliveries = []
        
        # Find matching subscriptions
        if subscription_id:
            sub = self._subscriptions.get(subscription_id)
            subscriptions = [sub] if sub and event in sub.events else []
        else:
            subscriptions = self.list_subscriptions(event=event)
        
        # Create delivery records
        for sub in subscriptions:
            delivery = WebhookDelivery(
                id=secrets.token_urlsafe(16),
                subscription_id=sub.id,
                event=event,
                payload=payload,
                status=WebhookStatus.PENDING,
            )
            self._deliveries[delivery.id] = delivery
            deliveries.append(delivery)
        
        # Deliver asynchronously
        await asyncio.gather(
            *[self._deliver(d) for d in deliveries],
            return_exceptions=True,
        )
        
        return deliveries
    
    async def _deliver(self, delivery: WebhookDelivery):
        """Deliver a webhook with retry logic."""
        subscription = self._subscriptions.get(delivery.subscription_id)
        if not subscription:
            delivery.status = WebhookStatus.FAILED
            delivery.error_message = "Subscription not found"
            return
        
        # Build payload
        webhook_payload = {
            "id": delivery.id,
            "event": delivery.event.value,
            "timestamp": datetime.utcnow().isoformat() + "Z",
            "data": delivery.payload,
        }
        
        payload_str = json.dumps(webhook_payload, separators=(",", ":"))
        
        # Sign payload
        signature = WebhookSigner.sign(payload_str, subscription.secret)
        
        # Attempt delivery with retries
        for attempt in range(self.MAX_RETRIES):
            delivery.attempts = attempt + 1
            delivery.last_attempt_at = datetime.utcnow()
            
            try:
                client = await self._get_client()
                response = await client.post(
                    subscription.url,
                    content=payload_str,
                    headers={
                        "Content-Type": "application/json",
                        "X-Webhook-Signature": signature,
                        "X-Webhook-Event": delivery.event.value,
                        "X-Webhook-ID": delivery.id,
                        "User-Agent": "SourceSage-Webhook/1.0",
                    },
                )
                
                delivery.response_status = response.status_code
                delivery.response_body = response.text[:1000]  # Limit stored response
                
                # Success: 2xx status codes
                if 200 <= response.status_code < 300:
                    delivery.status = WebhookStatus.DELIVERED
                    logger.info(
                        f"Webhook delivered",
                        extra={
                            "delivery_id": delivery.id,
                            "subscription_id": subscription.id,
                            "event": delivery.event.value,
                            "attempts": delivery.attempts,
                        }
                    )
                    return
                
                # Don't retry on 4xx errors (client error)
                if 400 <= response.status_code < 500:
                    delivery.status = WebhookStatus.FAILED
                    delivery.error_message = f"HTTP {response.status_code}"
                    logger.warning(
                        f"Webhook delivery failed (client error)",
                        extra={
                            "delivery_id": delivery.id,
                            "status": response.status_code,
                        }
                    )
                    return
                
                # 5xx errors: retry
                delivery.status = WebhookStatus.RETRYING
                
            except Exception as e:
                delivery.error_message = str(e)[:500]
                delivery.status = WebhookStatus.RETRYING
                logger.warning(
                    f"Webhook delivery attempt {attempt + 1} failed",
                    extra={
                        "delivery_id": delivery.id,
                        "error": str(e),
                    }
                )
            
            # Wait before retry (except on last attempt)
            if attempt < self.MAX_RETRIES - 1:
                delay = self.RETRY_DELAYS[min(attempt, len(self.RETRY_DELAYS) - 1)]
                await asyncio.sleep(delay)
        
        # All retries exhausted
        delivery.status = WebhookStatus.FAILED
        logger.error(
            f"Webhook delivery failed after {self.MAX_RETRIES} attempts",
            extra={
                "delivery_id": delivery.id,
                "subscription_id": subscription.id,
            }
        )
    
    async def close(self):
        """Close HTTP client."""
        if self._client and not self._client.is_closed:
            await self._client.aclose()


# Global instance
webhook_manager = WebhookManager()


def get_webhook_manager() -> WebhookManager:
    """Get the global webhook manager."""
    return webhook_manager


async def emit_webhook(
    event: WebhookEvent,
    payload: Dict[str, Any],
    subscription_id: Optional[str] = None,
) -> List[WebhookDelivery]:
    """Convenience function to emit a webhook event."""
    return await webhook_manager.emit(event, payload, subscription_id)
