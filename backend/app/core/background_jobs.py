"""
Background Job Queue

Simple in-memory job queue with Redis backend support for production.
Supports job scheduling, retries, and progress tracking.
"""
import asyncio
import uuid
import json
from enum import Enum
from typing import Optional, Dict, Any, List, Callable, Coroutine
from dataclasses import dataclass, field, asdict
from datetime import datetime, timedelta
from contextlib import asynccontextmanager
import logging

logger = logging.getLogger(__name__)


class JobStatus(Enum):
    """Job execution status."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    RETRYING = "retrying"
    CANCELLED = "cancelled"


class JobPriority(Enum):
    """Job priority levels."""
    LOW = 1
    NORMAL = 2
    HIGH = 3
    CRITICAL = 4


@dataclass
class Job:
    """Represents a background job."""
    id: str = field(default_factory=lambda: str(uuid.uuid4()))
    name: str = ""
    payload: Dict[str, Any] = field(default_factory=dict)
    status: JobStatus = JobStatus.PENDING
    priority: JobPriority = JobPriority.NORMAL
    created_at: datetime = field(default_factory=datetime.utcnow)
    scheduled_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    retries: int = 0
    max_retries: int = 3
    error: Optional[str] = None
    result: Optional[Any] = None
    progress: float = 0.0
    progress_message: str = ""
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert job to dictionary."""
        return {
            "id": self.id,
            "name": self.name,
            "payload": self.payload,
            "status": self.status.value,
            "priority": self.priority.value,
            "created_at": self.created_at.isoformat() if self.created_at else None,
            "scheduled_at": self.scheduled_at.isoformat() if self.scheduled_at else None,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "retries": self.retries,
            "max_retries": self.max_retries,
            "error": self.error,
            "result": self.result,
            "progress": self.progress,
            "progress_message": self.progress_message,
        }


@dataclass
class JobResult:
    """Result of a job execution."""
    success: bool
    data: Optional[Any] = None
    error: Optional[str] = None


class JobHandler:
    """Base class for job handlers."""
    
    async def execute(self, job: Job) -> JobResult:
        """Execute the job. Override in subclasses."""
        raise NotImplementedError
    
    async def on_success(self, job: Job, result: Any) -> None:
        """Called when job succeeds."""
        pass
    
    async def on_failure(self, job: Job, error: str) -> None:
        """Called when job fails."""
        pass


class BackgroundJobQueue:
    """Background job queue with async processing."""
    
    def __init__(self, max_workers: int = 5):
        self.max_workers = max_workers
        self._jobs: Dict[str, Job] = {}
        self._handlers: Dict[str, type] = {}
        self._queue: asyncio.PriorityQueue = asyncio.PriorityQueue()
        self._workers: List[asyncio.Task] = []
        self._running = False
        self._lock = asyncio.Lock()
    
    def register_handler(self, name: str, handler_class: type) -> None:
        """Register a job handler class."""
        self._handlers[name] = handler_class
    
    async def submit(
        self,
        name: str,
        payload: Dict[str, Any],
        priority: JobPriority = JobPriority.NORMAL,
        scheduled_at: Optional[datetime] = None,
        max_retries: int = 3
    ) -> Job:
        """Submit a new job to the queue."""
        if name not in self._handlers:
            raise ValueError(f"No handler registered for job type: {name}")
        
        job = Job(
            name=name,
            payload=payload,
            priority=priority,
            scheduled_at=scheduled_at,
            max_retries=max_retries,
        )
        
        async with self._lock:
            self._jobs[job.id] = job
        
        # Add to queue (priority, created_at, job_id)
        await self._queue.put((
            -priority.value,  # Negative for higher priority first
            job.created_at.timestamp(),
            job.id
        ))
        
        logger.info(f"Job submitted: {job.id} ({name})")
        return job
    
    async def get_job(self, job_id: str) -> Optional[Job]:
        """Get job by ID."""
        return self._jobs.get(job_id)
    
    async def cancel_job(self, job_id: str) -> bool:
        """Cancel a pending job."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status == JobStatus.PENDING:
                job.status = JobStatus.CANCELLED
                return True
            return False
    
    async def update_progress(
        self,
        job_id: str,
        progress: float,
        message: str = ""
    ) -> None:
        """Update job progress."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if job:
                job.progress = max(0.0, min(1.0, progress))
                if message:
                    job.progress_message = message
    
    async def start(self) -> None:
        """Start the job queue workers."""
        if self._running:
            return
        
        self._running = True
        for i in range(self.max_workers):
            task = asyncio.create_task(self._worker_loop(f"worker-{i}"))
            self._workers.append(task)
        
        logger.info(f"Started {self.max_workers} job workers")
    
    async def stop(self) -> None:
        """Stop the job queue workers."""
        self._running = False
        
        # Cancel all workers
        for worker in self._workers:
            worker.cancel()
        
        # Wait for workers to finish
        await asyncio.gather(*self._workers, return_exceptions=True)
        self._workers.clear()
        
        logger.info("Job queue stopped")
    
    async def _worker_loop(self, worker_id: str) -> None:
        """Worker loop that processes jobs."""
        while self._running:
            try:
                # Wait for a job with timeout
                try:
                    priority, created_at, job_id = await asyncio.wait_for(
                        self._queue.get(),
                        timeout=1.0
                    )
                except asyncio.TimeoutError:
                    continue
                
                await self._process_job(job_id)
                
            except asyncio.CancelledError:
                break
            except Exception as e:
                logger.error(f"Worker {worker_id} error: {e}")
    
    async def _process_job(self, job_id: str) -> None:
        """Process a single job."""
        async with self._lock:
            job = self._jobs.get(job_id)
            if not job or job.status != JobStatus.PENDING:
                return
            
            job.status = JobStatus.RUNNING
            job.started_at = datetime.utcnow()
        
        logger.info(f"Processing job: {job_id}")
        
        try:
            # Get handler
            handler_class = self._handlers.get(job.name)
            if not handler_class:
                raise ValueError(f"No handler for job type: {job.name}")
            
            handler = handler_class()
            
            # Execute job
            result = await handler.execute(job)
            
            async with self._lock:
                job = self._jobs[job_id]
                
                if result.success:
                    job.status = JobStatus.COMPLETED
                    job.result = result.data
                    job.progress = 1.0
                    await handler.on_success(job, result.data)
                    logger.info(f"Job completed: {job_id}")
                else:
                    raise Exception(result.error or "Job failed")
                    
        except Exception as e:
            async with self._lock:
                job = self._jobs[job_id]
                job.error = str(e)
                
                if job.retries < job.max_retries:
                    job.retries += 1
                    job.status = JobStatus.RETRYING
                    # Re-queue with delay
                    asyncio.create_task(self._retry_job(job_id, delay=5 * job.retries))
                    logger.warning(f"Job retrying: {job_id} (attempt {job.retries})")
                else:
                    job.status = JobStatus.FAILED
                    logger.error(f"Job failed: {job_id} - {e}")
                    
                    # Call failure handler
                    handler_class = self._handlers.get(job.name)
                    if handler_class:
                        handler = handler_class()
                        await handler.on_failure(job, str(e))
        
        finally:
            async with self._lock:
                if job_id in self._jobs:
                    self._jobs[job_id].completed_at = datetime.utcnow()
    
    async def _retry_job(self, job_id: str, delay: int) -> None:
        """Retry a failed job after delay."""
        await asyncio.sleep(delay)
        
        async with self._lock:
            job = self._jobs.get(job_id)
            if job and job.status == JobStatus.RETRYING:
                job.status = JobStatus.PENDING
                await self._queue.put((
                    -job.priority.value,
                    job.created_at.timestamp(),
                    job_id
                ))
    
    def get_jobs(
        self,
        status: Optional[JobStatus] = None,
        name: Optional[str] = None,
        limit: int = 100
    ) -> List[Job]:
        """Get jobs with optional filtering."""
        jobs = list(self._jobs.values())
        
        if status:
            jobs = [j for j in jobs if j.status == status]
        
        if name:
            jobs = [j for j in jobs if j.name == name]
        
        # Sort by created_at descending
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        
        return jobs[:limit]
    
    def get_stats(self) -> Dict[str, int]:
        """Get queue statistics."""
        stats = {status.value: 0 for status in JobStatus}
        for job in self._jobs.values():
            stats[job.status.value] += 1
        return stats


# Global job queue instance
job_queue = BackgroundJobQueue()


# Common job handlers
class SendEmailJob(JobHandler):
    """Job handler for sending emails."""
    
    async def execute(self, job: Job) -> JobResult:
        # Placeholder - integrate with email service
        await asyncio.sleep(0.1)  # Simulate work
        return JobResult(success=True, data={"sent": True})


class ProcessImageJob(JobHandler):
    """Job handler for image processing."""
    
    async def execute(self, job: Job) -> JobResult:
        # Placeholder - integrate with image optimizer
        await asyncio.sleep(0.5)  # Simulate work
        return JobResult(success=True, data={"processed": True})


class DataExportJob(JobHandler):
    """Job handler for data export."""
    
    async def execute(self, job: Job) -> JobResult:
        # Placeholder - integrate with export service
        await asyncio.sleep(1.0)  # Simulate work
        return JobResult(success=True, data={"export_url": "..."})


class WebhookRetryJob(JobHandler):
    """Job handler for retrying failed webhooks."""
    
    async def execute(self, job: Job) -> JobResult:
        # Placeholder - integrate with webhook delivery
        await asyncio.sleep(0.5)  # Simulate work
        return JobResult(success=True, data={"delivered": True})


# Register default handlers
def register_default_handlers():
    """Register default job handlers."""
    job_queue.register_handler("send_email", SendEmailJob)
    job_queue.register_handler("process_image", ProcessImageJob)
    job_queue.register_handler("data_export", DataExportJob)
    job_queue.register_handler("webhook_retry", WebhookRetryJob)


register_default_handlers()
