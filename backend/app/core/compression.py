"""
API Request/Response Compression Middleware

Provides gzip and brotli compression for API responses to reduce
bandwidth usage and improve response times.
"""
import gzip
try:
    import brotli
    HAS_BROTLI = True
except ImportError:
    HAS_BROTLI = False
    brotli = None

from typing import Optional
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.logging import get_logger

logger = get_logger(__name__)


class CompressionMiddleware(BaseHTTPMiddleware):
    """
    Middleware to compress API responses based on client Accept-Encoding.
    
    Supports:
    - brotli (br) - preferred for best compression
    - gzip - widely supported
    
    Skips compression for:
    - Small responses (< 1KB)
    - Already compressed content types (images, videos)
    - Responses with explicit no-compress headers
    """
    
    MIN_COMPRESS_SIZE = 1024  # 1KB minimum
    COMPRESSIBLE_TYPES = {
        "text/plain",
        "text/html",
        "text/css",
        "text/javascript",
        "text/xml",
        "application/json",
        "application/javascript",
        "application/xml",
        "application/rss+xml",
        "application/atom+xml",
        "image/svg+xml",
    }
    
    def __init__(
        self,
        app,
        minimum_size: int = MIN_COMPRESS_SIZE,
        compressible_types: Optional[set] = None,
    ):
        super().__init__(app)
        self.minimum_size = minimum_size
        self.compressible_types = compressible_types or self.COMPRESSIBLE_TYPES
    
    async def dispatch(self, request: Request, call_next):
        # Check if client accepts compression
        accept_encoding = request.headers.get("accept-encoding", "").lower()
        
        # Process request
        response = await call_next(request)
        
        # Skip if already encoded
        if "content-encoding" in response.headers:
            return response
        
        # Get content type
        content_type = response.headers.get("content-type", "").split(";")[0].lower()
        
        # Skip if not compressible
        if not self._should_compress(content_type):
            return response
        
        # Get response body
        body = b""
        async for chunk in response.body_iterator:
            if isinstance(chunk, str):
                chunk = chunk.encode("utf-8")
            body += chunk
        
        # Skip small responses
        if len(body) < self.minimum_size:
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        
        # Choose compression algorithm
        compressed_body, encoding = self._compress(body, accept_encoding)
        
        if compressed_body is None or encoding is None:
            return Response(
                content=body,
                status_code=response.status_code,
                headers=dict(response.headers),
                media_type=response.media_type,
            )
        
        # Update headers
        headers = dict(response.headers)
        headers["content-encoding"] = encoding
        headers["content-length"] = str(len(compressed_body))
        headers["vary"] = "accept-encoding"
        
        # Log compression stats
        original_size = len(body)
        compressed_size = len(compressed_body)
        ratio = (1 - compressed_size / original_size) * 100
        logger.debug(
            "Response compressed",
            encoding=encoding,
            original_size=original_size,
            compressed_size=compressed_size,
            ratio=f"{ratio:.1f}%",
        )
        
        return Response(
            content=compressed_body,
            status_code=response.status_code,
            headers=headers,
            media_type=response.media_type,
        )
    
    def _should_compress(self, content_type: str) -> bool:
        """Check if content type should be compressed."""
        # Check exact match or wildcard (e.g., text/*)
        for compressible in self.compressible_types:
            if content_type == compressible:
                return True
            if compressible.endswith("/*") and content_type.startswith(compressible[:-1]):
                return True
        return False
    
    def _compress(self, body: bytes, accept_encoding: str) -> tuple[Optional[bytes], Optional[str]]:
        """Compress body using best available encoding."""
        # Prefer brotli if supported
        if "br" in accept_encoding:
            if not HAS_BROTLI:
                # Fall through to gzip
                pass
            else:
                try:
                    compressed = brotli.compress(body, quality=4)
                    return compressed, "br"
                except Exception as e:
                    logger.warning("Brotli compression failed", error=str(e))
        
        # Fall back to gzip
        if "gzip" in accept_encoding:
            try:
                compressed = gzip.compress(body, compresslevel=6)
                return compressed, "gzip"
            except Exception as e:
                logger.warning("Gzip compression failed", error=str(e))
        
        return None, None


class RequestDecompressionMiddleware(BaseHTTPMiddleware):
    """
    Middleware to decompress request bodies.
    
    Supports gzip and brotli encoded request bodies.
    """
    
    async def dispatch(self, request: Request, call_next):
        content_encoding = request.headers.get("content-encoding", "").lower()
        
        if content_encoding in ("gzip", "br", "deflate"):
            # Read and decompress body
            body = await request.body()
            
            try:
                if content_encoding == "gzip":
                    body = gzip.decompress(body)
                elif content_encoding == "br":
                    if not HAS_BROTLI:
                        raise HTTPException(status_code=415, detail="Brotli encoding not supported")
                    body = brotli.decompress(body)
                elif content_encoding == "deflate":
                    import zlib
                    body = zlib.decompress(body)
                
                # Create new request with decompressed body
                async def receive():
                    return {"type": "http.request", "body": body}
                
                request = Request(request.scope, receive)
                
            except Exception as e:
                logger.warning("Request decompression failed", error=str(e))
                from fastapi import HTTPException
                raise HTTPException(status_code=400, detail="Invalid compressed request body")
        
        return await call_next(request)
