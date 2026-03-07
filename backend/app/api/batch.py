"""
Request batching API for efficient bulk operations.
Allows multiple operations to be executed in a single request.
"""
import asyncio
from typing import List, Dict, Any, Optional
from pydantic import BaseModel, Field
from fastapi import APIRouter, Depends, HTTPException, status

from app.core.auth import get_current_user
from app.core.logging import get_logger
from app.core.tracing import trace_function, start_span
from app.schemas.marketplace import AppCreate, AppUpdate
from app.services.marketplace_service import marketplace_service

logger = get_logger(__name__)
router = APIRouter(prefix="/batch", tags=["batch"])


class BatchOperation(BaseModel):
    """Single operation within a batch request."""
    id: str = Field(..., description="Unique identifier for this operation")
    method: str = Field(..., pattern="^(GET|POST|PUT|PATCH|DELETE)$")
    path: str = Field(..., description="API path for the operation")
    body: Optional[Dict[str, Any]] = Field(None, description="Request body")
    headers: Optional[Dict[str, str]] = Field(default_factory=dict)


class BatchRequest(BaseModel):
    """Batch request containing multiple operations."""
    operations: List[BatchOperation] = Field(
        ..., 
        min_length=1, 
        max_length=50,
        description="List of operations to execute"
    )
    sequential: bool = Field(
        False,
        description="If true, operations execute sequentially; if false, in parallel"
    )
    continue_on_error: bool = Field(
        True,
        description="If true, continue executing remaining operations after an error"
    )


class BatchOperationResponse(BaseModel):
    """Response for a single operation in a batch."""
    id: str
    status: int
    headers: Dict[str, str] = Field(default_factory=dict)
    body: Optional[Any] = None
    error: Optional[str] = None
    duration_ms: float


class BatchResponse(BaseModel):
    """Response containing results for all operations."""
    results: List[BatchOperationResponse]
    total_duration_ms: float
    success_count: int
    error_count: int


# Map of paths to handlers
PATH_HANDLERS = {
    "/marketplace/apps": {
        "GET": "list_apps",
        "POST": "create_app",
    },
    "/marketplace/apps/{slug}": {
        "GET": "get_app",
        "PUT": "update_app",
        "PATCH": "patch_app",
        "DELETE": "delete_app",
    },
    "/marketplace/categories": {
        "GET": "list_categories",
    },
}


@router.post("/execute", response_model=BatchResponse)
@trace_function("batch_execute")
async def execute_batch(
    request: BatchRequest,
    current_user: Dict = Depends(get_current_user)
) -> BatchResponse:
    """
    Execute multiple operations in a single request.
    
    - **sequential**: Execute operations one at a time (default: parallel)
    - **continue_on_error**: Continue after errors (default: true)
    - **max 50 operations** per batch
    
    Example:
    ```json
    {
      "operations": [
        {"id": "1", "method": "GET", "path": "/marketplace/apps/app-1"},
        {"id": "2", "method": "GET", "path": "/marketplace/apps/app-2"}
      ]
    }
    ```
    """
    import time
    start_time = time.time()
    
    results: List[BatchOperationResponse] = []
    
    with start_span("batch_operations", {"operation_count": len(request.operations)}):
        if request.sequential:
            # Execute sequentially
            for operation in request.operations:
                result = await _execute_operation(operation, current_user)
                results.append(result)
                
                if result.error and not request.continue_on_error:
                    break
        else:
            # Execute in parallel
            tasks = [
                _execute_operation(op, current_user) 
                for op in request.operations
            ]
            results = await asyncio.gather(*tasks, return_exceptions=True)
            
            # Handle any exceptions
            processed_results = []
            for i, result in enumerate(results):
                if isinstance(result, Exception):
                    processed_results.append(BatchOperationResponse(
                        id=request.operations[i].id,
                        status=500,
                        error=str(result),
                        duration_ms=0
                    ))
                else:
                    processed_results.append(result)
            results = processed_results
    
    total_duration = (time.time() - start_time) * 1000
    success_count = sum(1 for r in results if r.error is None)
    error_count = len(results) - success_count
    
    logger.info(
        f"Batch execution completed",
        extra={
            "operation_count": len(request.operations),
            "success_count": success_count,
            "error_count": error_count,
            "total_duration_ms": total_duration,
        }
    )
    
    return BatchResponse(
        results=results,
        total_duration_ms=total_duration,
        success_count=success_count,
        error_count=error_count,
    )


async def _execute_operation(
    operation: BatchOperation, 
    current_user: Dict
) -> BatchOperationResponse:
    """Execute a single batch operation."""
    import time
    start_time = time.time()
    
    try:
        # Route to appropriate handler based on path and method
        result = await _route_operation(operation, current_user)
        
        duration = (time.time() - start_time) * 1000
        
        return BatchOperationResponse(
            id=operation.id,
            status=result.get("status", 200),
            headers=result.get("headers", {}),
            body=result.get("body"),
            duration_ms=duration
        )
        
    except HTTPException as e:
        duration = (time.time() - start_time) * 1000
        return BatchOperationResponse(
            id=operation.id,
            status=e.status_code,
            error=e.detail,
            duration_ms=duration
        )
    except Exception as e:
        logger.error(f"Batch operation failed: {e}", extra={"operation_id": operation.id})
        duration = (time.time() - start_time) * 1000
        return BatchOperationResponse(
            id=operation.id,
            status=500,
            error="Internal server error",
            duration_ms=duration
        )


async def _route_operation(
    operation: BatchOperation,
    current_user: Dict
) -> Dict[str, Any]:
    """Route operation to appropriate handler."""
    path = operation.path
    method = operation.method
    
    # Simple routing for marketplace endpoints
    if path == "/marketplace/apps" and method == "GET":
        # List apps
        apps = await marketplace_service.list_apps()
        return {"status": 200, "body": apps}
    
    elif path == "/marketplace/categories" and method == "GET":
        # List categories
        categories = await marketplace_service.list_categories()
        return {"status": 200, "body": categories}
    
    elif path.startswith("/marketplace/apps/") and method == "GET":
        # Get single app
        slug = path.split("/")[-1]
        app = await marketplace_service.get_app_by_slug(slug)
        if app:
            return {"status": 200, "body": app}
        else:
            raise HTTPException(status_code=404, detail="App not found")
    
    # Add more routes as needed
    
    raise HTTPException(
        status_code=status.HTTP_400_BAD_REQUEST,
        detail=f"Unsupported operation: {method} {path}"
    )


@router.get("/health")
async def batch_health():
    """Health check for batch processing."""
    return {"status": "healthy", "max_operations": 50}
