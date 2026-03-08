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

from fastapi import FastAPI
from fastapi.testclient import TestClient
from starlette.responses import PlainTextResponse

from app.core.compression import CompressionMiddleware, RequestDecompressionMiddleware


class TestCompressionMiddleware:
    """Test CompressionMiddleware"""
    
    @pytest.fixture
    def app(self):
        app = FastAPI()
        app.add_middleware(CompressionMiddleware)
        
        @app.get("/test")
        def test_endpoint():
            return {"message": "test" * 100}  # Make it large enough to compress
        
        @app.get("/small")
        def small_endpoint():
            return {"message": "hi"}  # Too small to compress
        
        return app
    
    @pytest.fixture
    def client(self, app):
        return TestClient(app)
    
    def test_compression_gzip(self, client):
        """Test gzip compression"""
        response = client.get("/test", headers={"Accept-Encoding": "gzip"})
        
        assert response.status_code == 200
        assert response.headers.get("content-encoding") == "gzip"
        
        # Verify it's actually compressed
        decompressed = gzip.decompress(response.content)
        assert b"test" in decompressed
    
    def test_compression_brotli(self, client):
        """Test brotli compression"""
        response = client.get("/test", headers={"Accept-Encoding": "br, gzip"})
        
        assert response.status_code == 200
        # Brotli is preferred, should be used
        pytest.skip("brotli not available") if not HAS_BROTLI else None
        assert response.headers.get("content-encoding") == "br"
        
        # Verify it's actually compressed
        if not HAS_BROTLI: return
        decompressed = brotli.decompress(response.content)
        assert b"test" in decompressed
    
    def test_no_compression_small_response(self, client):
        """Test small responses are not compressed"""
        response = client.get("/small", headers={"Accept-Encoding": "gzip"})
        
        assert response.status_code == 200
        assert "content-encoding" not in response.headers
    
    def test_no_compression_without_accept_encoding(self, client):
        """Test no compression without Accept-Encoding header"""
        response = client.get("/test")
        
        assert response.status_code == 200
        assert "content-encoding" not in response.headers


class TestRequestDecompressionMiddleware:
    """Test RequestDecompressionMiddleware"""
    
    @pytest.fixture
    def app(self):
        app = FastAPI()
        app.add_middleware(RequestDecompressionMiddleware)
        
        @app.post("/upload")
        async def upload_endpoint(request):
            body = await request.body()
            return {"received": body.decode()}
        
        return app
    
    @pytest.fixture
    def client(self, app):
        return TestClient(app)
    
    def test_gzip_decompression(self, client):
        """Test gzip request decompression"""
        original = b'{"data": "test content"}'
        compressed = gzip.compress(original)
        
        response = client.post(
            "/upload",
            data=compressed,
            headers={
                "Content-Encoding": "gzip",
                "Content-Type": "application/json",
            }
        )
        
        assert response.status_code == 200
        assert "test content" in response.json()["received"]
    
    def test_brotli_decompression(self, client):
        """Test brotli request decompression"""
        original = b'{"data": "test content"}'
        try:
            compressed = brotli.compress(original)
        except NameError:
            pytest.skip("brotli not available")
        
        response = client.post(
            "/upload",
            data=compressed,
            headers={
                "Content-Encoding": "br",
                "Content-Type": "application/json",
            }
        )
        
        assert response.status_code == 200
        assert "test content" in response.json()["received"]
