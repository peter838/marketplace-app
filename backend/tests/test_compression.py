"""
Tests for Compression Middleware
"""
import pytest
import gzip
try:
    import brotli
    HAS_BROTLI = True
except ImportError:
    HAS_BROTLI = False

from unittest.mock import MagicMock, AsyncMock, patch

from app.core.compression import CompressionMiddleware, RequestDecompressionMiddleware


class TestCompressionMiddleware:
    """Test CompressionMiddleware"""
    
    def test_should_compress_json(self):
        """Test JSON content type is compressible"""
        middleware = CompressionMiddleware(app=None)
        assert middleware._should_compress("application/json") is True
    
    def test_should_compress_html(self):
        """Test HTML content type is compressible"""
        middleware = CompressionMiddleware(app=None)
        assert middleware._should_compress("text/html") is True
    
    def test_should_not_compress_image(self):
        """Test image content type is not compressible"""
        middleware = CompressionMiddleware(app=None)
        assert middleware._should_compress("image/jpeg") is False
    
    def test_compress_gzip(self):
        """Test gzip compression"""
        middleware = CompressionMiddleware(app=None)
        body = b'{"message": "test content for compression"}' * 100
        
        compressed, encoding = middleware._compress(body, "gzip")
        
        assert encoding == "gzip"
        assert compressed is not None
        
        # Verify it can be decompressed
        decompressed = gzip.decompress(compressed)
        assert decompressed == body
    
    @pytest.mark.skipif(not HAS_BROTLI, reason="brotli not available")
    def test_compress_brotli(self):
        """Test brotli compression"""
        middleware = CompressionMiddleware(app=None)
        body = b'{"message": "test content for compression"}' * 100
        
        compressed, encoding = middleware._compress(body, "br, gzip")
        
        assert encoding == "br"
        assert compressed is not None
        
        # Verify it can be decompressed
        decompressed = brotli.decompress(compressed)
        assert decompressed == body
    
    def test_no_compression_unsupported_encoding(self):
        """Test no compression for unsupported encoding"""
        middleware = CompressionMiddleware(app=None)
        body = b'test content'
        
        compressed, encoding = middleware._compress(body, "unsupported")
        
        assert compressed is None
        assert encoding is None


class TestRequestDecompressionMiddleware:
    """Test RequestDecompressionMiddleware"""
    
    @pytest.mark.asyncio
    async def test_decompression_middleware_init(self):
        """Test middleware initializes correctly"""
        middleware = RequestDecompressionMiddleware(app=None)
        assert middleware is not None
