"""
Dead Letter Queue (DLQ) for Failed Background Jobs
Ensures no jobs are lost and provides visibility into failures.
"""
import asyncio
import json
from typing import Optional, Dict, Any, List, Callable
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from enum import Enum
import logging

logger = logging.getLogger(__name__)


class DLQStatus(str, Enum):
    """DLQ entry statuses."""
    PENDING = "pending"
    RETRYING = "retrying"
    FAILED = "failed"
    RESOLVED = "resolved"


@dataclass
class DLQEntry:
    """Represents a failed job in the DLQ."""
    id: str
    job_type: str
    payload: Dict[str, Any]
    error: str
    error_type: str
    traceback: Optional[str]
    created_at: datetime
    retry_count: int = 0
    max_retries: int = 3
    status: DLQStatus = DLQStatus.PENDING
    last_retry_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    resolution_notes: Optional[str] = None
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary."""
        data = asdict(self)
        # Convert datetime objects to ISO format strings
        for key in ['created_at', 'last_retry_at', 'resolved_at']:
            if data.get(key):
                data[key] = data[key].isoformat()
        return data
    
    def can_retry(self) -> bool:
        """Check if entry can be retried."""
        return (
            self.retry_count < self.max_retries and
            self.status in [DLQStatus.PENDING, DLQStatus.RETRYING]
        )
    
    def next_retry_delay(self) -> int:
        """Calculate next retry delay in seconds (exponential backoff)."""
        # Exponential backoff: 5min, 15min, 45min
        delays = [300, 900, 2700]
        return delays[min(self.retry_count, len(delays) - 1)]


class DeadLetterQueue:
    """
    Dead Letter Queue for managing failed background jobs.
    
    Features:
    - Automatic retry with exponential backoff
    - Visibility into failure patterns
    - Manual resolution capabilities
    - Alerting on DLQ growth
    """
    
    def __init__(
        self,
        max_size: int = 10000,
        retry_enabled: bool = True,
        alert_threshold: int = 100,
        alert_callback: Optional[Callable[[int], None]] = None,
    ):
        self.max_size = max_size
        self.retry_enabled = retry_enabled
        self.alert_threshold = alert_threshold
        self.alert_callback = alert_callback
        
        self._entries: Dict[str, DLQEntry] = {}
        self._handlers: Dict[str, Callable] = {}
        self._lock = asyncio.Lock()
        self._retry_task: Optional[asyncio.Task] = None
        self._running = False
    
    def register_handler(self, job_type: str, handler: Callable) -> None:
        """Register a retry handler for a job type."""
        self._handlers[job_type] = handler
        logger.info(f"Registered DLQ handler for job type: {job_type}")
    
    async def start(self) -> None:
        """Start the DLQ processor."""
        if self._running:
            return
        
        self._running = True
        if self.retry_enabled:
            self._retry_task = asyncio.create_task(self._retry_loop())
        
        logger.info("Dead Letter Queue processor started")
    
    async def stop(self) -> None:
        """Stop the DLQ processor."""
        self._running = False
        
        if self._retry_task:
            self._retry_task.cancel()
            try:
                await self._retry_task
            except asyncio.CancelledError:
                pass
        
        logger.info("Dead Letter Queue processor stopped")
    
    async def add(
        self,
        job_type: str,
        payload: Dict[str, Any],
        error: str,
        error_type: str = "Exception",
        traceback: Optional[str] = None,
        max_retries: int = 3,
    ) -> str:
        """
        Add a failed job to the DLQ.
        
        Returns:
            The ID of the DLQ entry
        """
        entry_id = f"{job_type}_{datetime.utcnow().timestamp()}"
        
        entry = DLQEntry(
            id=entry_id,
            job_type=job_type,
            payload=payload,
            error=error,
            error_type=error_type,
            traceback=traceback,
            created_at=datetime.utcnow(),
            max_retries=max_retries,
        )
        
        async with self._lock:
            # Check size limit
            if len(self._entries) >= self.max_size:
                # Remove oldest resolved entries first
                resolved = [
                    (k, v) for k, v in self._entries.items()
                    if v.status == DLQStatus.RESOLVED
                ]
                if resolved:
                    oldest = min(resolved, key=lambda x: x[1].resolved_at)
                    del self._entries[oldest[0]]
                else:
                    logger.error("DLQ is full and no resolved entries to remove")
                    raise RuntimeError("Dead Letter Queue is full")
            
            self._entries[entry_id] = entry
            current_size = len(self._entries)
        
        logger.warning(
            f"Job added to DLQ",
            job_type=job_type,
            entry_id=entry_id,
            error=error,
            dlq_size=current_size,
        )
        
        # Check alert threshold
        if current_size >= self.alert_threshold and self.alert_callback:
            try:
                self.alert_callback(current_size)
            except Exception as e:
                logger.error(f"DLQ alert callback failed: {e}")
        
        return entry_id
    
    async def get(self, entry_id: str) -> Optional[DLQEntry]:
        """Get a DLQ entry by ID."""
        async with self._lock:
            return self._entries.get(entry_id)
    
    async def list_entries(
        self,
        status: Optional[DLQStatus] = None,
        job_type: Optional[str] = None,
        limit: int = 100,
        offset: int = 0,
    ) -> List[DLQEntry]:
        """List DLQ entries with optional filtering."""
        async with self._lock:
            entries = list(self._entries.values())
        
        if status:
            entries = [e for e in entries if e.status == status]
        if job_type:
            entries = [e for e in entries if e.job_type == job_type]
        
        # Sort by created_at descending
        entries.sort(key=lambda e: e.created_at, reverse=True)
        
        return entries[offset:offset + limit]
    
    async def retry(self, entry_id: str) -> bool:
        """Manually retry a DLQ entry."""
        async with self._lock:
            entry = self._entries.get(entry_id)
            if not entry:
                return False
            
            if entry.status == DLQStatus.RESOLVED:
                logger.warning(f"Cannot retry resolved entry: {entry_id}")
                return False
            
            entry.status = DLQStatus.RETRYING
        
        return await self._process_retry(entry)
    
    async def resolve(
        self,
        entry_id: str,
        notes: Optional[str] = None,
    ) -> bool:
        """Mark a DLQ entry as resolved."""
        async with self._lock:
            entry = self._entries.get(entry_id)
            if not entry:
                return False
            
            entry.status = DLQStatus.RESOLVED
            entry.resolved_at = datetime.utcnow()
            entry.resolution_notes = notes
        
        logger.info(f"DLQ entry resolved: {entry_id}", notes=notes)
        return True
    
    async def delete(self, entry_id: str) -> bool:
        """Delete a DLQ entry."""
        async with self._lock:
            if entry_id in self._entries:
                del self._entries[entry_id]
                return True
            return False
    
    async def get_stats(self) -> Dict[str, Any]:
        """Get DLQ statistics."""
        async with self._lock:
            entries = list(self._entries.values())
        
        total = len(entries)
        by_status = {
            status.value: len([e for e in entries if e.status == status])
            for status in DLQStatus
        }
        by_type = {}
        for entry in entries:
            by_type[entry.job_type] = by_type.get(entry.job_type, 0) + 1
        
        oldest_pending = None
        pending = [e for e in entries if e.status == DLQStatus.PENDING]
        if pending:
            oldest = min(pending, key=lambda e: e.created_at)
            oldest_pending = oldest.created_at.isoformat()
        
        return {
            "total_entries": total,
            "by_status": by_status,
            "by_job_type": by_type,
            "max_size": self.max_size,
            "utilization_percent": round((total / self.max_size) * 100, 2),
            "retry_enabled": self.retry_enabled,
            "oldest_pending": oldest_pending,
        }
    
    async def _retry_loop(self) -> None:
        """Background task for automatic retries."""
        while self._running:
            try:
                await self._process_pending_retries()
                await asyncio.sleep(60)  # Check every minute
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Error in DLQ retry loop: {e}")
                await asyncio.sleep(60)
    
    async def _process_pending_retries(self) -> None:
        """Process entries that are due for retry."""
        now = datetime.utcnow()
        
        async with self._lock:
            pending = [
                e for e in self._entries.values()
                if e.status == DLQStatus.PENDING and e.can_retry()
            ]
        
        for entry in pending:
            # Check if enough time has passed since last retry
            if entry.last_retry_at:
                delay = timedelta(seconds=entry.next_retry_delay())
                if now - entry.last_retry_at < delay:
                    continue
            
            # Update status
            async with self._lock:
                entry.status = DLQStatus.RETRYING
                entry.retry_count += 1
                entry.last_retry_at = now
            
            # Process retry
            asyncio.create_task(self._process_retry(entry))
    
    async def _process_retry(self, entry: DLQEntry) -> bool:
        """Process a single retry."""
        handler = self._handlers.get(entry.job_type)
        if not handler:
            logger.error(f"No handler registered for job type: {entry.job_type}")
            async with self._lock:
                entry.status = DLQStatus.FAILED
            return False
        
        try:
            logger.info(
                f"Retrying DLQ entry",
                entry_id=entry.id,
                job_type=entry.job_type,
                attempt=entry.retry_count,
            )
            
            await handler(entry.payload)
            
            # Success - mark as resolved
            async with self._lock:
                entry.status = DLQStatus.RESOLVED
                entry.resolved_at = datetime.utcnow()
                entry.resolution_notes = f"Auto-resolved on retry attempt {entry.retry_count}"
            
            logger.info(f"DLQ entry retry succeeded: {entry.id}")
            return True
            
        except Exception as e:
            logger.error(
                f"DLQ entry retry failed: {entry.id}",
                error=str(e),
                attempt=entry.retry_count,
            )
            
            async with self._lock:
                if entry.retry_count >= entry.max_retries:
                    entry.status = DLQStatus.FAILED
                else:
                    entry.status = DLQStatus.PENDING
            
            return False


# Global DLQ instance
dead_letter_queue = DeadLetterQueue()
