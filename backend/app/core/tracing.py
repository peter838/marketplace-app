"""
Distributed tracing with OpenTelemetry.
Provides request tracing across services for debugging and monitoring.
"""
import functools
import asyncio
from contextlib import contextmanager
from typing import Optional, Callable, Any

from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)

# Try to import OpenTelemetry
try:
    from opentelemetry import trace
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.sdk.resources import Resource, SERVICE_NAME, SERVICE_VERSION
    from opentelemetry.trace import Status, StatusCode
    from opentelemetry.propagate import extract, inject, set_global_textmap
    from opentelemetry.propagators.composite import CompositePropagator
    from opentelemetry.propagators.b3 import B3Format
    from opentelemetry.trace.propagation.tracecontext import TraceContextTextMapPropagator
    OPENTELEMETRY_AVAILABLE = True
    OTEL_STATUS = Status
    OTEL_STATUS_CODE = StatusCode
except ImportError:
    OPENTELEMETRY_AVAILABLE = False
    OTEL_STATUS = None
    OTEL_STATUS_CODE = None
    logger.info("OpenTelemetry not available, tracing disabled")

# Global tracer provider
_tracer_provider: Optional[Any] = None
_tracer: Optional[Any] = None


class MockTracer:
    """Mock tracer when OpenTelemetry is not available."""
    
    def start_as_current_span(self, *args, **kwargs):
        class MockSpan:
            def set_attributes(self, *args, **kwargs):
                pass
            def set_attribute(self, *args, **kwargs):
                pass
            def set_status(self, *args, **kwargs):
                pass
            def record_exception(self, *args, **kwargs):
                pass
            def __enter__(self):
                return self
            def __exit__(self, *args):
                pass
        return MockSpan()


def init_tracing() -> Optional[Any]:
    """Initialize OpenTelemetry tracing."""
    global _tracer_provider, _tracer
    
    if not OPENTELEMETRY_AVAILABLE:
        return None
    
    if _tracer_provider is not None:
        return _tracer_provider
    
    try:
        # Configure propagators for distributed tracing
        set_global_textmap(CompositePropagator([
            TraceContextTextMapPropagator(),
            B3Format(),
        ]))
        
        # Create resource with service info
        resource = Resource.create({
            SERVICE_NAME: settings.PROJECT_NAME,
            SERVICE_VERSION: settings.VERSION,
            "deployment.environment": settings.ENVIRONMENT,
        })
        
        # Create tracer provider
        _tracer_provider = TracerProvider(resource=resource)
        
        # Configure OTLP exporter if endpoint is set
        otlp_endpoint = getattr(settings, 'OTLP_ENDPOINT', None)
        
        if otlp_endpoint:
            exporter = OTLPSpanExporter(endpoint=otlp_endpoint)
            span_processor = BatchSpanProcessor(exporter)
            _tracer_provider.add_span_processor(span_processor)
            logger.info(f"Tracing initialized with OTLP endpoint: {otlp_endpoint}")
        else:
            # Console exporter for development
            from opentelemetry.sdk.trace.export import ConsoleSpanExporter
            exporter = ConsoleSpanExporter()
            span_processor = BatchSpanProcessor(exporter)
            _tracer_provider.add_span_processor(span_processor)
            logger.info("Tracing initialized with console exporter")
        
        # Set as global tracer provider
        trace.set_tracer_provider(_tracer_provider)
        _tracer = trace.get_tracer(__name__)
        
        return _tracer_provider
        
    except Exception as e:
        logger.error(f"Failed to initialize tracing: {e}")
        return None


def get_tracer():
    """Get the global tracer instance."""
    global _tracer
    if _tracer is None:
        if OPENTELEMETRY_AVAILABLE:
            init_tracing()
        else:
            _tracer = MockTracer()
    return _tracer


@contextmanager
def start_span(name: str, attributes: Optional[dict] = None, parent=None):
    """Context manager for starting a span."""
    tracer = get_tracer()
    with tracer.start_as_current_span(name, attributes=attributes, parent=parent) as span:
        yield span


def trace_function(name: Optional[str] = None, attributes: Optional[dict] = None):
    """Decorator to trace a function."""
    def decorator(func: Callable) -> Callable:
        span_name = name or func.__qualname__
        
        @functools.wraps(func)
        async def async_wrapper(*args, **kwargs):
            tracer = get_tracer()
            with tracer.start_as_current_span(span_name) as span:
                if attributes:
                    if hasattr(span, 'set_attributes'):
                        span.set_attributes(attributes)
                
                # Add function arguments as attributes (sanitized)
                if hasattr(span, 'set_attribute'):
                    span.set_attribute("function.args_count", len(args))
                    span.set_attribute("function.kwargs_count", len(kwargs))
                
                try:
                    result = await func(*args, **kwargs)
                    if hasattr(span, 'set_status') and OTEL_STATUS:
                        span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.OK))
                    return result
                except Exception as e:
                    if hasattr(span, 'set_status') and OTEL_STATUS:
                        span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.ERROR, str(e)))
                    if hasattr(span, 'record_exception'):
                        span.record_exception(e)
                    raise
        
        @functools.wraps(func)
        def sync_wrapper(*args, **kwargs):
            tracer = get_tracer()
            with tracer.start_as_current_span(span_name) as span:
                if attributes:
                    if hasattr(span, 'set_attributes'):
                        span.set_attributes(attributes)
                
                if hasattr(span, 'set_attribute'):
                    span.set_attribute("function.args_count", len(args))
                    span.set_attribute("function.kwargs_count", len(kwargs))
                
                try:
                    result = func(*args, **kwargs)
                    if hasattr(span, 'set_status') and OTEL_STATUS:
                        span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.OK))
                    return result
                except Exception as e:
                    if hasattr(span, 'set_status') and OTEL_STATUS:
                        span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.ERROR, str(e)))
                    if hasattr(span, 'record_exception'):
                        span.record_exception(e)
                    raise
        
        if asyncio.iscoroutinefunction(func):
            return async_wrapper
        return sync_wrapper
    
    return decorator


class TracingMiddleware:
    """FastAPI middleware for request tracing."""
    
    def __init__(self, app):
        self.app = app
    
    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        
        tracer = get_tracer()
        
        # Extract trace context from headers
        headers = dict(scope.get("headers", []))
        
        if OPENTELEMETRY_AVAILABLE:
            context = extract(headers)
        else:
            context = None
        
        # Start span for the request
        span_name = f"{scope['method']} {scope['path']}"
        with tracer.start_as_current_span(
            span_name,
            context=context,
        ) as span:
            # Add request attributes
            if hasattr(span, 'set_attributes'):
                span.set_attributes({
                    "http.method": scope["method"],
                    "http.url": scope.get("path", ""),
                    "http.scheme": scope.get("scheme", "http"),
                })
            
            # Add correlation ID if present
            correlation_id = headers.get(b"x-request-id", b"").decode() if b"x-request-id" in headers else None
            if correlation_id and hasattr(span, 'set_attribute'):
                span.set_attribute("correlation_id", correlation_id)
            
            # Process the request
            try:
                await self.app(scope, receive, send)
                if hasattr(span, 'set_status') and OTEL_STATUS:
                    span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.OK))
            except Exception as e:
                if hasattr(span, 'set_status') and OTEL_STATUS:
                    span.set_status(OTEL_STATUS(OTEL_STATUS_CODE.ERROR, str(e)))
                raise
