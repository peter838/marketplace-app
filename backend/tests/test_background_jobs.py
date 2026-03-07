"""Tests for background job queue."""
import pytest
import asyncio
from datetime import datetime, timedelta

from app.core.background_jobs import (
    Job,
    JobStatus,
    JobPriority,
    JobResult,
    JobHandler,
    BackgroundJobQueue,
    job_queue,
    SendEmailJob,
    ProcessImageJob,
    DataExportJob,
)


class TestJob:
    """Test Job dataclass."""
    
    def test_job_creation(self):
        """Test creating a job."""
        job = Job(
            name="test_job",
            payload={"key": "value"},
            priority=JobPriority.HIGH
        )
        
        assert job.name == "test_job"
        assert job.payload == {"key": "value"}
        assert job.priority == JobPriority.HIGH
        assert job.status == JobStatus.PENDING
        assert job.id is not None
    
    def test_job_to_dict(self):
        """Test converting job to dictionary."""
        job = Job(name="test", payload={})
        job_dict = job.to_dict()
        
        assert job_dict["name"] == "test"
        assert job_dict["status"] == "pending"
        assert "id" in job_dict
        assert "created_at" in job_dict


class TestJobResult:
    """Test JobResult dataclass."""
    
    def test_success_result(self):
        """Test successful job result."""
        result = JobResult(success=True, data={"result": "ok"})
        assert result.success is True
        assert result.data == {"result": "ok"}
    
    def test_failure_result(self):
        """Test failed job result."""
        result = JobResult(success=False, error="Something went wrong")
        assert result.success is False
        assert result.error == "Something went wrong"


class MockJobHandler(JobHandler):
    """Mock job handler for testing."""
    
    def __init__(self, should_fail=False, fail_count=0):
        self.should_fail = should_fail
        self.fail_count = fail_count
        self.attempts = 0
        self.success_called = False
        self.failure_called = False
    
    async def execute(self, job: Job) -> JobResult:
        self.attempts += 1
        if self.should_fail and self.attempts <= self.fail_count:
            return JobResult(success=False, error="Failed")
        # Always fail if should_fail is True and fail_count is 0
        if self.should_fail and self.fail_count == 0:
            return JobResult(success=False, error="Always fails")
        return JobResult(success=True, data={"attempts": self.attempts})
    
    async def on_success(self, job: Job, result):
        self.success_called = True
    
    async def on_failure(self, job: Job, error):
        self.failure_called = True


class TestBackgroundJobQueue:
    """Test BackgroundJobQueue."""
    
    @pytest.fixture
    def queue(self):
        """Create a fresh job queue."""
        return BackgroundJobQueue(max_workers=2)
    
    def test_register_handler(self, queue):
        """Test registering a job handler."""
        queue.register_handler("test", MockJobHandler)
        assert "test" in queue._handlers
    
    @pytest.mark.asyncio
    async def test_submit_job(self, queue):
        """Test submitting a job."""
        queue.register_handler("test", MockJobHandler)
        
        job = await queue.submit("test", {"key": "value"})
        
        assert job.name == "test"
        assert job.payload == {"key": "value"}
        assert job.status == JobStatus.PENDING
        assert job.id in queue._jobs
    
    @pytest.mark.asyncio
    async def test_submit_unknown_handler(self, queue):
        """Test submitting job with unregistered handler."""
        with pytest.raises(ValueError, match="No handler registered"):
            await queue.submit("unknown", {})
    
    @pytest.mark.asyncio
    async def test_job_execution_success(self, queue):
        """Test successful job execution."""
        queue.register_handler("mock_success", MockJobHandler)
        await queue.start()
        
        job = await queue.submit("mock_success", {})
        
        # Manually trigger processing
        await queue._process_job(job.id)
        
        assert queue._jobs[job.id].status == JobStatus.COMPLETED
        assert queue._jobs[job.id].result == {"attempts": 1}
    
    @pytest.mark.asyncio
    async def test_job_execution_failure(self, queue):
        """Test job execution with failure."""
        # Create a handler that always fails
        class AlwaysFailHandler(JobHandler):
            async def execute(self, job: Job) -> JobResult:
                return JobResult(success=False, error="Always fails")
        
        queue.register_handler("mock_fail", AlwaysFailHandler)
        await queue.start()
        
        job = await queue.submit("mock_fail", {}, max_retries=0)
        
        # Manually trigger processing
        await queue._process_job(job.id)
        
        assert queue._jobs[job.id].status == JobStatus.FAILED
    
    @pytest.mark.asyncio
    async def test_job_retry(self, queue):
        """Test job retry on failure."""
        queue.register_handler("mock_retry", lambda: MockJobHandler(should_fail=True, fail_count=1))
        await queue.start()
        
        job = await queue.submit("mock_retry", {}, max_retries=2)
        
        # Manually trigger processing
        await queue._process_job(job.id)
        
        # Should be retrying
        assert queue._jobs[job.id].status == JobStatus.RETRYING
        assert queue._jobs[job.id].retries == 1


class TestDefaultJobHandlers:
    """Test default job handlers."""
    
    @pytest.mark.asyncio
    async def test_send_email_job(self):
        """Test SendEmailJob handler."""
        handler = SendEmailJob()
        job = Job(name="send_email", payload={"to": "test@example.com"})
        
        result = await handler.execute(job)
        
        assert result.success is True
        assert result.data["sent"] is True
    
    @pytest.mark.asyncio
    async def test_process_image_job(self):
        """Test ProcessImageJob handler."""
        handler = ProcessImageJob()
        job = Job(name="process_image", payload={"image": "test.jpg"})
        
        result = await handler.execute(job)
        
        assert result.success is True
        assert result.data["processed"] is True
    
    @pytest.mark.asyncio
    async def test_data_export_job(self):
        """Test DataExportJob handler."""
        handler = DataExportJob()
        job = Job(name="data_export", payload={"format": "json"})
        
        result = await handler.execute(job)
        
        assert result.success is True
        assert "export_url" in result.data


class TestJobQueueStats:
    """Test job queue statistics."""
    
    @pytest.mark.asyncio
    async def test_get_stats(self):
        """Test getting queue statistics."""
        queue = BackgroundJobQueue()
        queue.register_handler("test", MockJobHandler)
        
        # Add jobs with different statuses
        job1 = await queue.submit("test", {})
        job2 = await queue.submit("test", {})
        job3 = await queue.submit("test", {})
        
        # Manually set statuses
        queue._jobs[job1.id].status = JobStatus.COMPLETED
        queue._jobs[job2.id].status = JobStatus.FAILED
        queue._jobs[job3.id].status = JobStatus.PENDING
        
        stats = queue.get_stats()
        
        assert stats["completed"] == 1
        assert stats["failed"] == 1
        assert stats["pending"] == 1
    
    @pytest.mark.asyncio
    async def test_get_jobs_filtered(self):
        """Test getting jobs with filters."""
        queue = BackgroundJobQueue()
        queue.register_handler("test", MockJobHandler)
        queue.register_handler("other", MockJobHandler)
        
        job1 = await queue.submit("test", {})
        job2 = await queue.submit("other", {})
        
        # Filter by name
        jobs = queue.get_jobs(name="test")
        assert len(jobs) == 1
        assert jobs[0].name == "test"


class TestJobPriority:
    """Test job priority handling."""
    
    @pytest.mark.asyncio
    async def test_priority_ordering(self):
        """Test that jobs are processed by priority."""
        queue = BackgroundJobQueue()
        queue.register_handler("test", MockJobHandler)
        
        # Submit jobs with different priorities
        low_job = await queue.submit("test", {}, priority=JobPriority.LOW)
        high_job = await queue.submit("test", {}, priority=JobPriority.HIGH)
        normal_job = await queue.submit("test", {}, priority=JobPriority.NORMAL)
        
        # Check queue order (highest priority first)
        items = []
        while not queue._queue.empty():
            items.append(await queue._queue.get())
        
        # Items should be in priority order (HIGH, NORMAL, LOW)
        assert queue._jobs[items[0][2]].priority == JobPriority.HIGH
        assert queue._jobs[items[1][2]].priority == JobPriority.NORMAL
        assert queue._jobs[items[2][2]].priority == JobPriority.LOW


class TestGlobalJobQueue:
    """Test global job queue instance."""
    
    def test_job_queue_exists(self):
        """Test that global job_queue exists."""
        assert job_queue is not None
        assert isinstance(job_queue, BackgroundJobQueue)
    
    def test_default_handlers_registered(self):
        """Test that default handlers are registered."""
        assert "send_email" in job_queue._handlers
        assert "process_image" in job_queue._handlers
        assert "data_export" in job_queue._handlers
        assert "webhook_retry" in job_queue._handlers
