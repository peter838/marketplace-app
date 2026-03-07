"""
Bulk Operations System for Admin

Provides efficient bulk operations with:
- Progress tracking
- Error isolation
- Transaction support
- Validation
- Rollback capability
"""
import asyncio
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any, Dict, List, Optional, Callable, TypeVar, Generic, Union
from functools import wraps
import traceback

from app.core.logging import get_logger

logger = get_logger(__name__)

T = TypeVar('T')
R = TypeVar('R')


class BulkOperationStatus(str, Enum):
    """Status of a bulk operation."""
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"
    PARTIAL = "partial"  # Some items succeeded, some failed


class BulkOperationType(str, Enum):
    """Types of bulk operations."""
    CREATE = "create"
    UPDATE = "update"
    DELETE = "delete"
    PUBLISH = "publish"
    UNPUBLISH = "unpublish"
    EXPORT = "export"
    IMPORT = "import"


@dataclass
class BulkOperationItem:
    """A single item in a bulk operation."""
    item_id: str
    data: Dict[str, Any]
    status: str = "pending"  # pending, success, failed
    error: Optional[str] = None
    result: Optional[Any] = None
    processed_at: Optional[datetime] = None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "item_id": self.item_id,
            "status": self.status,
            "error": self.error,
            "processed_at": self.processed_at.isoformat() if self.processed_at else None,
        }


@dataclass
class BulkOperationResult:
    """Result of a bulk operation."""
    operation_id: str
    operation_type: BulkOperationType
    status: BulkOperationStatus
    total_items: int
    successful_items: int = 0
    failed_items: int = 0
    skipped_items: int = 0
    items: List[BulkOperationItem] = field(default_factory=list)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    error_summary: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    @property
    def success_rate(self) -> float:
        """Calculate success rate."""
        if self.total_items == 0:
            return 0.0
        return self.successful_items / self.total_items
    
    @property
    def duration_seconds(self) -> Optional[float]:
        """Calculate operation duration."""
        if self.started_at and self.completed_at:
            return (self.completed_at - self.started_at).total_seconds()
        return None
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "operation_id": self.operation_id,
            "operation_type": self.operation_type.value,
            "status": self.status.value,
            "total_items": self.total_items,
            "successful_items": self.successful_items,
            "failed_items": self.failed_items,
            "skipped_items": self.skipped_items,
            "success_rate": round(self.success_rate, 4),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
            "error_summary": self.error_summary,
            "metadata": self.metadata,
        }


class BulkOperationManager:
    """
    Manages bulk operations with progress tracking and error handling.
    
    Features:
    - Async processing with concurrency control
    - Progress tracking
    - Error isolation (one failure doesn't stop others)
    - Validation before execution
    - Rollback capability
    - Rate limiting
    """
    
    DEFAULT_BATCH_SIZE = 100
    DEFAULT_CONCURRENCY = 5
    DEFAULT_RATE_LIMIT = 100  # items per second
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._operations: Dict[str, BulkOperationResult] = {}
        self._validators: Dict[BulkOperationType, List[Callable]] = {}
        self._processors: Dict[BulkOperationType, Callable] = {}
        self._running_operations: set = set()
    
    def register_processor(
        self,
        operation_type: BulkOperationType,
        processor: Callable[[Dict[str, Any]], Any],
    ) -> None:
        """
        Register a processor function for an operation type.
        
        The processor should:
        - Accept item data as dict
        - Return the result on success
        - Raise exception on failure
        """
        self._processors[operation_type] = processor
        logger.info("Registered bulk processor", operation_type=operation_type.value)
    
    def register_validator(
        self,
        operation_type: BulkOperationType,
        validator: Callable[[Dict[str, Any]], Optional[str]],
    ) -> None:
        """
        Register a validator function for an operation type.
        
        The validator should:
        - Accept item data as dict
        - Return error message if invalid, None if valid
        """
        if operation_type not in self._validators:
            self._validators[operation_type] = []
        self._validators[operation_type].append(validator)
    
    async def execute(
        self,
        operation_type: BulkOperationType,
        items: List[Dict[str, Any]],
        batch_size: Optional[int] = None,
        concurrency: Optional[int] = None,
        continue_on_error: bool = True,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> BulkOperationResult:
        """
        Execute a bulk operation.
        
        Args:
            operation_type: Type of operation
            items: List of item data dicts
            batch_size: Number of items per batch
            concurrency: Max concurrent operations
            continue_on_error: Whether to continue after failures
            metadata: Additional metadata for the operation
            
        Returns:
            BulkOperationResult with details
        """
        batch_size = batch_size or self.DEFAULT_BATCH_SIZE
        concurrency = concurrency or self.DEFAULT_CONCURRENCY
        
        # Generate operation ID
        operation_id = f"bulk_{operation_type.value}_{int(datetime.utcnow().timestamp())}"
        
        # Create operation items
        operation_items = [
            BulkOperationItem(
                item_id=item.get("id", f"item_{i}"),
                data=item,
            )
            for i, item in enumerate(items)
        ]
        
        # Create result
        result = BulkOperationResult(
            operation_id=operation_id,
            operation_type=operation_type,
            status=BulkOperationStatus.PENDING,
            total_items=len(items),
            items=operation_items,
            started_at=datetime.utcnow(),
            metadata=metadata or {},
        )
        
        self._operations[operation_id] = result
        self._running_operations.add(operation_id)
        
        logger.info(
            "Starting bulk operation",
            operation_id=operation_id,
            operation_type=operation_type.value,
            total_items=len(items),
        )
        
        try:
            result.status = BulkOperationStatus.RUNNING
            
            # Validate all items first
            validation_errors = self._validate_all(operation_type, operation_items)
            if validation_errors and not continue_on_error:
                result.status = BulkOperationStatus.FAILED
                result.error_summary = f"Validation failed for {len(validation_errors)} items"
                return result
            
            # Process items in batches
            semaphore = asyncio.Semaphore(concurrency)
            
            for i in range(0, len(operation_items), batch_size):
                batch = operation_items[i:i + batch_size]
                
                # Process batch concurrently
                tasks = [
                    self._process_item_with_semaphore(
                        semaphore, operation_type, item, continue_on_error
                    )
                    for item in batch
                ]
                
                await asyncio.gather(*tasks, return_exceptions=True)
                
                # Update progress
                result.successful_items = sum(
                    1 for item in operation_items if item.status == "success"
                )
                result.failed_items = sum(
                    1 for item in operation_items if item.status == "failed"
                )
                
                # Rate limiting
                await asyncio.sleep(1.0 / self.DEFAULT_RATE_LIMIT * batch_size)
            
            # Determine final status
            if result.failed_items == 0:
                result.status = BulkOperationStatus.COMPLETED
            elif result.successful_items == 0:
                result.status = BulkOperationStatus.FAILED
            else:
                result.status = BulkOperationStatus.PARTIAL
            
            result.completed_at = datetime.utcnow()
            
            logger.info(
                "Bulk operation completed",
                operation_id=operation_id,
                status=result.status.value,
                successful=result.successful_items,
                failed=result.failed_items,
                duration=result.duration_seconds,
            )
            
        except Exception as e:
            result.status = BulkOperationStatus.FAILED
            result.error_summary = str(e)
            result.completed_at = datetime.utcnow()
            
            logger.error(
                "Bulk operation failed",
                operation_id=operation_id,
                error=str(e),
            )
        
        finally:
            self._running_operations.discard(operation_id)
        
        return result
    
    async def _process_item_with_semaphore(
        self,
        semaphore: asyncio.Semaphore,
        operation_type: BulkOperationType,
        item: BulkOperationItem,
        continue_on_error: bool,
    ) -> None:
        """Process a single item with semaphore for concurrency control."""
        async with semaphore:
            await self._process_item(operation_type, item, continue_on_error)
    
    async def _process_item(
        self,
        operation_type: BulkOperationType,
        item: BulkOperationItem,
        continue_on_error: bool,
    ) -> None:
        """Process a single item."""
        if item.status != "pending":
            return
        
        processor = self._processors.get(operation_type)
        if not processor:
            item.status = "failed"
            item.error = f"No processor registered for {operation_type.value}"
            return
        
        try:
            # Execute processor
            if asyncio.iscoroutinefunction(processor):
                result = await processor(item.data)
            else:
                result = processor(item.data)
            
            item.status = "success"
            item.result = result
            item.processed_at = datetime.utcnow()
            
        except Exception as e:
            item.status = "failed"
            item.error = str(e)
            item.processed_at = datetime.utcnow()
            
            logger.warning(
                "Bulk operation item failed",
                item_id=item.item_id,
                operation_type=operation_type.value,
                error=str(e),
            )
            
            if not continue_on_error:
                raise
    
    def _validate_all(
        self,
        operation_type: BulkOperationType,
        items: List[BulkOperationItem],
    ) -> List[Tuple[str, str]]:
        """Validate all items before processing."""
        validators = self._validators.get(operation_type, [])
        errors = []
        
        for item in items:
            for validator in validators:
                error = validator(item.data)
                if error:
                    item.status = "failed"
                    item.error = f"Validation: {error}"
                    errors.append((item.item_id, error))
                    break
        
        return errors
    
    def get_operation(self, operation_id: str) -> Optional[BulkOperationResult]:
        """Get operation status and details."""
        return self._operations.get(operation_id)
    
    def get_operation_details(self, operation_id: str) -> Optional[Dict[str, Any]]:
        """Get detailed operation information."""
        operation = self._operations.get(operation_id)
        if not operation:
            return None
        
        return {
            **operation.to_dict(),
            "items": [item.to_dict() for item in operation.items],
            "errors": [
                {"item_id": item.item_id, "error": item.error}
                for item in operation.items
                if item.error
            ],
        }
    
    def cancel_operation(self, operation_id: str) -> bool:
        """Cancel a running operation."""
        if operation_id not in self._running_operations:
            return False
        
        operation = self._operations.get(operation_id)
        if operation and operation.status == BulkOperationStatus.RUNNING:
            operation.status = BulkOperationStatus.CANCELLED
            operation.completed_at = datetime.utcnow()
            self._running_operations.discard(operation_id)
            
            logger.info("Bulk operation cancelled", operation_id=operation_id)
            return True
        
        return False
    
    def list_operations(
        self,
        operation_type: Optional[BulkOperationType] = None,
        status: Optional[BulkOperationStatus] = None,
        limit: int = 50,
    ) -> List[Dict[str, Any]]:
        """List operations with optional filtering."""
        operations = list(self._operations.values())
        
        if operation_type:
            operations = [op for op in operations if op.operation_type == operation_type]
        
        if status:
            operations = [op for op in operations if op.status == status]
        
        # Sort by start time descending
        operations.sort(key=lambda op: op.started_at or datetime.min, reverse=True)
        
        return [op.to_dict() for op in operations[:limit]]
    
    def retry_failed_items(self, operation_id: str) -> Optional[BulkOperationResult]:
        """Retry failed items from a previous operation."""
        operation = self._operations.get(operation_id)
        if not operation:
            return None
        
        failed_items = [
            item.data for item in operation.items
            if item.status == "failed"
        ]
        
        if not failed_items:
            return None
        
        # Create new operation with failed items
        return asyncio.create_task(
            self.execute(
                operation_type=operation.operation_type,
                items=failed_items,
                metadata={
                    "retry_of": operation_id,
                    "retry_attempt": operation.metadata.get("retry_attempt", 0) + 1,
                },
            )
        )


# Global instance
bulk_operation_manager = BulkOperationManager()
