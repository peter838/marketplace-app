"""
Tests for webhooks module
"""
import pytest
import json
import hmac
import hashlib
from datetime import datetime
from unittest.mock import MagicMock, patch, AsyncMock

from app.core.webhooks import (
    WebhookEvent,
    WebhookStatus,
    WebhookSubscription,
    WebhookDelivery,
    WebhookSigner,
    WebhookManager,
    webhook_manager,
    get_webhook_manager,
    emit_webhook,
)


class TestWebhookEvent:
    """Test WebhookEvent enum"""
    
    def test_app_created_event(self):
        """Test APP_CREATED event"""
        assert WebhookEvent.APP_CREATED == "app.created"
    
    def test_app_updated_event(self):
        """Test APP_UPDATED event"""
        assert WebhookEvent.APP_UPDATED == "app.updated"
    
    def test_app_deleted_event(self):
        """Test APP_DELETED event"""
        assert WebhookEvent.APP_DELETED == "app.deleted"
    
    def test_app_published_event(self):
        """Test APP_PUBLISHED event"""
        assert WebhookEvent.APP_PUBLISHED == "app.published"
    
    def test_app_unpublished_event(self):
        """Test APP_UNPUBLISHED event"""
        assert WebhookEvent.APP_UNPUBLISHED == "app.unpublished"
    
    def test_app_installed_event(self):
        """Test APP_INSTALLED event"""
        assert WebhookEvent.APP_INSTALLED == "app.installed"
    
    def test_app_uninstalled_event(self):
        """Test APP_UNINSTALLED event"""
        assert WebhookEvent.APP_UNINSTALLED == "app.uninstalled"
    
    def test_review_created_event(self):
        """Test REVIEW_CREATED event"""
        assert WebhookEvent.REVIEW_CREATED == "review.created"
    
    def test_review_updated_event(self):
        """Test REVIEW_UPDATED event"""
        assert WebhookEvent.REVIEW_UPDATED == "review.updated"
    
    def test_ping_event(self):
        """Test PING event"""
        assert WebhookEvent.PING == "ping"
    
    def test_is_string_enum(self):
        """Test that WebhookEvent is a string enum"""
        assert isinstance(WebhookEvent.APP_CREATED, str)


class TestWebhookStatus:
    """Test WebhookStatus enum"""
    
    def test_pending_status(self):
        """Test PENDING status"""
        assert WebhookStatus.PENDING == "pending"
    
    def test_delivered_status(self):
        """Test DELIVERED status"""
        assert WebhookStatus.DELIVERED == "delivered"
    
    def test_failed_status(self):
        """Test FAILED status"""
        assert WebhookStatus.FAILED == "failed"
    
    def test_retrying_status(self):
        """Test RETRYING status"""
        assert WebhookStatus.RETRYING == "retrying"
    
    def test_is_string_enum(self):
        """Test that WebhookStatus is a string enum"""
        assert isinstance(WebhookStatus.PENDING, str)


class TestWebhookSubscription:
    """Test WebhookSubscription dataclass"""
    
    def test_create_subscription(self):
        """Test creating a webhook subscription"""
        sub = WebhookSubscription(
            id="sub_123",
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
            secret="secret123",
        )
        assert sub.id == "sub_123"
        assert sub.url == "https://example.com/webhook"
        assert sub.events == [WebhookEvent.APP_CREATED]
        assert sub.secret == "secret123"
        assert sub.active is True
        assert sub.created_at is None
        assert sub.metadata is None
    
    def test_create_with_optional_fields(self):
        """Test creating subscription with optional fields"""
        now = datetime.utcnow()
        sub = WebhookSubscription(
            id="sub_123",
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
            secret="secret123",
            active=False,
            created_at=now,
            metadata={"key": "value"},
        )
        assert sub.active is False
        assert sub.created_at == now
        assert sub.metadata == {"key": "value"}


class TestWebhookDelivery:
    """Test WebhookDelivery dataclass"""
    
    def test_create_delivery(self):
        """Test creating a webhook delivery"""
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id="sub_123",
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        assert delivery.id == "del_123"
        assert delivery.subscription_id == "sub_123"
        assert delivery.event == WebhookEvent.APP_CREATED
        assert delivery.payload == {"app_id": "123"}
        assert delivery.status == WebhookStatus.PENDING
        assert delivery.attempts == 0
        assert delivery.last_attempt_at is None
        assert delivery.response_status is None
        assert delivery.response_body is None
        assert delivery.error_message is None


class TestWebhookSigner:
    """Test WebhookSigner class"""
    
    def test_sign_creates_signature(self):
        """Test that sign creates a signature"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        signature = WebhookSigner.sign(payload, secret)
        
        assert signature.startswith("t=")
        assert ",v1=" in signature
    
    def test_sign_includes_timestamp(self):
        """Test that signature includes timestamp"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        signature = WebhookSigner.sign(payload, secret)
        
        # Extract timestamp
        parts = signature.split(",")
        timestamp_part = parts[0]
        assert timestamp_part.startswith("t=")
        timestamp = int(timestamp_part[2:])
        assert timestamp > 0
    
    def test_sign_same_payload_different_timestamps(self):
        """Test that same payload produces signatures with timestamps"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        sig1 = WebhookSigner.sign(payload, secret)
        sig2 = WebhookSigner.sign(payload, secret)
        
        # Both should have timestamps and signatures
        assert sig1.startswith("t=")
        assert sig2.startswith("t=")
        assert ",v1=" in sig1
        assert ",v1=" in sig2
    
    def test_verify_valid_signature(self):
        """Test verifying a valid signature"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        signature = WebhookSigner.sign(payload, secret)
        
        result = WebhookSigner.verify(signature, payload, secret)
        assert result is True
    
    def test_verify_invalid_signature(self):
        """Test verifying with wrong secret"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        signature = WebhookSigner.sign(payload, secret)
        
        result = WebhookSigner.verify(signature, payload, "wrong_secret")
        assert result is False
    
    def test_verify_tampered_payload(self):
        """Test verifying with tampered payload"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        signature = WebhookSigner.sign(payload, secret)
        
        result = WebhookSigner.verify(signature, '{"event": "tampered"}', secret)
        assert result is False
    
    def test_verify_missing_timestamp(self):
        """Test verifying signature without timestamp"""
        result = WebhookSigner.verify("v1=abc123", "payload", "secret")
        assert result is False
    
    def test_verify_missing_signature(self):
        """Test verifying signature without v1 signature"""
        result = WebhookSigner.verify("t=1234567890", "payload", "secret")
        assert result is False
    
    def test_verify_old_timestamp(self):
        """Test verifying signature with old timestamp"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        
        # Create signature with old timestamp
        old_timestamp = 1000000000  # Way in the past
        signed_payload = f"{old_timestamp}.{payload}"
        sig = hmac.new(
            secret.encode(),
            signed_payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        signature = f"t={old_timestamp},v1={sig}"
        
        result = WebhookSigner.verify(signature, payload, secret)
        assert result is False
    
    def test_verify_future_timestamp(self):
        """Test verifying signature with future timestamp"""
        payload = '{"event": "test"}'
        secret = "my_secret"
        
        # Create signature with future timestamp
        future_timestamp = 9999999999  # Way in the future
        signed_payload = f"{future_timestamp}.{payload}"
        sig = hmac.new(
            secret.encode(),
            signed_payload.encode(),
            hashlib.sha256,
        ).hexdigest()
        signature = f"t={future_timestamp},v1={sig}"
        
        result = WebhookSigner.verify(signature, payload, secret)
        assert result is False
    
    def test_verify_malformed_signature(self):
        """Test verifying malformed signature"""
        result = WebhookSigner.verify("not-a-valid-signature", "payload", "secret")
        assert result is False
    
    def test_verify_invalid_timestamp_format(self):
        """Test verifying signature with invalid timestamp"""
        result = WebhookSigner.verify("t=not-a-number,v1=abc123", "payload", "secret")
        assert result is False


class TestWebhookManager:
    """Test WebhookManager class"""
    
    @pytest.fixture
    def manager(self):
        """Create a fresh webhook manager"""
        return WebhookManager()
    
    def test_init(self, manager):
        """Test manager initialization"""
        assert manager._subscriptions == {}
        assert manager._deliveries == {}
        assert manager._event_handlers == {}
        assert manager._client is None
        assert manager.MAX_RETRIES == 5
        assert manager.RETRY_DELAYS == [1, 5, 15, 60, 300]
        assert manager.TIMEOUT_SECONDS == 30
    
    def test_subscribe_creates_subscription(self, manager):
        """Test subscribing creates a subscription"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        assert sub.id in manager._subscriptions
        assert sub.url == "https://example.com/webhook"
        assert sub.events == [WebhookEvent.APP_CREATED]
        assert sub.active is True
        assert len(sub.secret) > 0
    
    def test_subscribe_with_metadata(self, manager):
        """Test subscribing with metadata"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
            metadata={"app": "test"},
        )
        
        assert sub.metadata == {"app": "test"}
    
    def test_unsubscribe_removes_subscription(self, manager):
        """Test unsubscribing removes subscription"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        result = manager.unsubscribe(sub.id)
        assert result is True
        assert sub.id not in manager._subscriptions
    
    def test_unsubscribe_nonexistent_returns_false(self, manager):
        """Test unsubscribing nonexistent subscription returns False"""
        result = manager.unsubscribe("nonexistent-id")
        assert result is False
    
    def test_get_subscription(self, manager):
        """Test getting a subscription by ID"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        retrieved = manager.get_subscription(sub.id)
        assert retrieved == sub
    
    def test_get_subscription_nonexistent(self, manager):
        """Test getting nonexistent subscription returns None"""
        result = manager.get_subscription("nonexistent-id")
        assert result is None
    
    def test_list_subscriptions_all(self, manager):
        """Test listing all subscriptions"""
        sub1 = manager.subscribe(
            url="https://example.com/webhook1",
            events=[WebhookEvent.APP_CREATED],
        )
        sub2 = manager.subscribe(
            url="https://example.com/webhook2",
            events=[WebhookEvent.APP_UPDATED],
        )
        
        subs = manager.list_subscriptions()
        assert len(subs) == 2
        assert sub1 in subs
        assert sub2 in subs
    
    def test_list_subscriptions_active_only(self, manager):
        """Test listing only active subscriptions"""
        sub1 = manager.subscribe(
            url="https://example.com/webhook1",
            events=[WebhookEvent.APP_CREATED],
        )
        sub2 = manager.subscribe(
            url="https://example.com/webhook2",
            events=[WebhookEvent.APP_UPDATED],
        )
        sub2.active = False
        
        subs = manager.list_subscriptions(active_only=True)
        assert len(subs) == 1
        assert sub1 in subs
        assert sub2 not in subs
    
    def test_list_subscriptions_by_event(self, manager):
        """Test listing subscriptions by event"""
        sub1 = manager.subscribe(
            url="https://example.com/webhook1",
            events=[WebhookEvent.APP_CREATED],
        )
        sub2 = manager.subscribe(
            url="https://example.com/webhook2",
            events=[WebhookEvent.APP_UPDATED],
        )
        
        subs = manager.list_subscriptions(event=WebhookEvent.APP_CREATED)
        assert len(subs) == 1
        assert sub1 in subs
        assert sub2 not in subs
    
    @pytest.mark.asyncio
    async def test_emit_to_specific_subscription(self, manager):
        """Test emitting to a specific subscription"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        with patch.object(manager, '_deliver', new_callable=AsyncMock) as mock_deliver:
            deliveries = await manager.emit(
                event=WebhookEvent.APP_CREATED,
                payload={"app_id": "123"},
                subscription_id=sub.id,
            )
            
            assert len(deliveries) == 1
            assert deliveries[0].subscription_id == sub.id
            assert deliveries[0].event == WebhookEvent.APP_CREATED
    
    @pytest.mark.asyncio
    async def test_emit_to_all_matching(self, manager):
        """Test emitting to all matching subscriptions"""
        sub1 = manager.subscribe(
            url="https://example.com/webhook1",
            events=[WebhookEvent.APP_CREATED],
        )
        sub2 = manager.subscribe(
            url="https://example.com/webhook2",
            events=[WebhookEvent.APP_CREATED],
        )
        sub3 = manager.subscribe(
            url="https://example.com/webhook3",
            events=[WebhookEvent.APP_UPDATED],
        )
        
        with patch.object(manager, '_deliver', new_callable=AsyncMock) as mock_deliver:
            deliveries = await manager.emit(
                event=WebhookEvent.APP_CREATED,
                payload={"app_id": "123"},
            )
            
            assert len(deliveries) == 2
            sub_ids = [d.subscription_id for d in deliveries]
            assert sub1.id in sub_ids
            assert sub2.id in sub_ids
            assert sub3.id not in sub_ids
    
    @pytest.mark.asyncio
    async def test_emit_no_matching_subscriptions(self, manager):
        """Test emitting when no subscriptions match"""
        deliveries = await manager.emit(
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
        )
        
        assert len(deliveries) == 0
    
    @pytest.mark.asyncio
    async def test_emit_subscription_not_found(self, manager):
        """Test emitting to nonexistent subscription"""
        deliveries = await manager.emit(
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            subscription_id="nonexistent-id",
        )
        
        assert len(deliveries) == 0
    
    @pytest.mark.asyncio
    async def test_emit_inactive_subscription_skipped(self, manager):
        """Test that inactive subscriptions are skipped"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        sub.active = False
        
        deliveries = await manager.emit(
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
        )
        
        assert len(deliveries) == 0
    
    @pytest.mark.asyncio
    async def test_deliver_success(self, manager):
        """Test successful webhook delivery"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id=sub.id,
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = "OK"
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.is_closed = False
        
        with patch.object(manager, '_get_client', return_value=mock_client):
            await manager._deliver(delivery)
        
        assert delivery.status == WebhookStatus.DELIVERED
        assert delivery.attempts == 1
        assert delivery.response_status == 200
    
    @pytest.mark.asyncio
    async def test_deliver_client_error_no_retry(self, manager):
        """Test that 4xx errors don't trigger retry"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id=sub.id,
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 400
        mock_response.text = "Bad Request"
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.is_closed = False
        
        with patch.object(manager, '_get_client', return_value=mock_client):
            await manager._deliver(delivery)
        
        assert delivery.status == WebhookStatus.FAILED
        assert delivery.attempts == 1  # No retries
    
    @pytest.mark.asyncio
    async def test_deliver_server_error_triggers_retry(self, manager):
        """Test that 5xx errors trigger retry"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id=sub.id,
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        
        mock_response = MagicMock()
        mock_response.status_code = 500
        mock_response.text = "Internal Server Error"
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(return_value=mock_response)
        mock_client.is_closed = False
        
        with patch.object(manager, '_get_client', return_value=mock_client):
            with patch('asyncio.sleep', new_callable=AsyncMock):
                await manager._deliver(delivery)
        
        assert delivery.status == WebhookStatus.FAILED
        assert delivery.attempts == manager.MAX_RETRIES
    
    @pytest.mark.asyncio
    async def test_deliver_subscription_not_found(self, manager):
        """Test delivery when subscription is not found"""
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id="nonexistent-id",
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        
        await manager._deliver(delivery)
        
        assert delivery.status == WebhookStatus.FAILED
        assert "Subscription not found" in delivery.error_message
    
    @pytest.mark.asyncio
    async def test_deliver_exception_triggers_retry(self, manager):
        """Test that exceptions trigger retry"""
        sub = manager.subscribe(
            url="https://example.com/webhook",
            events=[WebhookEvent.APP_CREATED],
        )
        
        delivery = WebhookDelivery(
            id="del_123",
            subscription_id=sub.id,
            event=WebhookEvent.APP_CREATED,
            payload={"app_id": "123"},
            status=WebhookStatus.PENDING,
        )
        
        mock_client = AsyncMock()
        mock_client.post = AsyncMock(side_effect=Exception("Connection error"))
        mock_client.is_closed = False
        
        with patch.object(manager, '_get_client', return_value=mock_client):
            with patch('asyncio.sleep', new_callable=AsyncMock):
                await manager._deliver(delivery)
        
        assert delivery.status == WebhookStatus.FAILED
        assert delivery.attempts == manager.MAX_RETRIES
        assert "Connection error" in delivery.error_message
    
    @pytest.mark.asyncio
    async def test_get_client_creates_client(self, manager):
        """Test that _get_client creates a new client"""
        client = await manager._get_client()
        
        assert client is not None
        assert manager._client == client
    
    @pytest.mark.asyncio
    async def test_get_client_reuses_existing(self, manager):
        """Test that _get_client reuses existing client"""
        client1 = await manager._get_client()
        client2 = await manager._get_client()
        
        assert client1 == client2
    
    @pytest.mark.asyncio
    async def test_get_client_recreate_if_closed(self, manager):
        """Test that _get_client recreates if closed"""
        client1 = await manager._get_client()
        
        # Close the client
        await client1.aclose()
        
        client2 = await manager._get_client()
        
        assert client1 != client2
    
    @pytest.mark.asyncio
    async def test_close_client(self, manager):
        """Test closing the HTTP client"""
        mock_client = AsyncMock()
        mock_client.is_closed = False
        manager._client = mock_client
        
        await manager.close()
        
        mock_client.aclose.assert_called_once()


class TestGlobalWebhookManager:
    """Test global webhook manager functions"""
    
    def test_get_webhook_manager_returns_singleton(self):
        """Test that get_webhook_manager returns the global instance"""
        manager1 = get_webhook_manager()
        manager2 = get_webhook_manager()
        
        assert manager1 is manager2
        assert manager1 is webhook_manager
    
    @pytest.mark.asyncio
    async def test_emit_webhook_convenience(self):
        """Test emit_webhook convenience function"""
        with patch.object(webhook_manager, 'emit', new_callable=AsyncMock) as mock_emit:
            mock_emit.return_value = []
            
            await emit_webhook(
                event=WebhookEvent.APP_CREATED,
                payload={"app_id": "123"},
            )
            
            mock_emit.assert_called_once_with(
                WebhookEvent.APP_CREATED,
                {"app_id": "123"},
                None,
            )
