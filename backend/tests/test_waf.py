"""
Tests for Web Application Firewall (WAF)
"""
import pytest
from fastapi import Request
from unittest.mock import MagicMock

from app.core.waf import (
    WAFEngine, 
    WAFMiddleware, 
    ThreatLevel, 
    BlockReason,
    get_waf_engine,
    reset_waf_engine
)


class TestWAFEngine:
    """Test WAF engine"""
    
    @pytest.fixture
    def waf(self):
        reset_waf_engine()
        return WAFEngine()
    
    @pytest.fixture
    def mock_request(self):
        request = MagicMock(spec=Request)
        request.url.path = "/api/test"
        request.url.query = ""
        request.url.__str__ = lambda self: "http://test.com/api/test"
        request.query_params = {}
        request.headers = {
            "user-agent": "Mozilla/5.0 Test Browser",
            "host": "test.com"
        }
        request.client.host = "192.168.1.1"
        return request
    
    def test_waf_engine_initialization(self, waf):
        """Test WAF engine initializes with rules"""
        assert len(waf.rules) > 0
        stats = waf.get_stats()
        assert stats["total_rules"] > 0
    
    def test_sql_injection_detection(self, waf, mock_request):
        """Test SQL injection pattern detection"""
        mock_request.url.__str__ = lambda self: "http://test.com/api/apps?id=1' OR '1'='1"
        mock_request.query_params = {"id": "1' OR '1'='1"}
        
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["blocked"] is True
        assert result["reason"] == BlockReason.SQL_INJECTION.value
    
    def test_xss_detection(self, waf, mock_request):
        """Test XSS pattern detection"""
        mock_request.headers["referer"] = "<script>alert('xss')</script>"
        mock_request.url.__str__ = lambda self: "http://test.com/api/test"
        
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["blocked"] is True
        assert result["reason"] == BlockReason.XSS.value
    
    def test_path_traversal_detection(self, waf, mock_request):
        """Test path traversal detection"""
        mock_request.url.__str__ = lambda self: "http://test.com/api/files/../../../etc/passwd"
        mock_request.url.path = "/api/files/../../../etc/passwd"
        
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["blocked"] is True
        assert result["reason"] == BlockReason.PATH_TRAVERSAL.value
    
    def test_command_injection_detection(self, waf, mock_request):
        """Test command injection pattern detection"""
        # Use a command injection pattern that doesn't trigger SQL injection first
        # Using pipe command pattern: | cat /etc/passwd
        mock_request.url.__str__ = lambda self: "http://test.com/api/test?file=| ls /tmp"
        mock_request.query_params = {"file": "| ls /tmp"}
        
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["blocked"] is True
        assert result["reason"] == BlockReason.COMMAND_INJECTION.value
        assert result["threat_level"] == ThreatLevel.CRITICAL.value
    
    def test_safe_request_passes(self, waf, mock_request):
        """Test safe requests are not blocked"""
        mock_request.url.path = "/api/marketplace/apps"
        mock_request.url.__str__ = lambda self: "http://test.com/api/marketplace/apps?page=1&category=productivity"
        mock_request.query_params = {"page": "1", "category": "productivity"}
        
        result = waf.analyze_request(mock_request)
        
        assert result is None
    
    def test_rate_limit_detection(self, waf, mock_request):
        """Test rate limit anomaly detection"""
        mock_request.url.__str__ = lambda self: "http://test.com/api/test"
        
        # Simulate many requests
        for i in range(150):
            mock_request.url.path = f"/api/test{i}"
            mock_request.url.__str__ = lambda self, idx=i: f"http://test.com/api/test{idx}"
            waf.analyze_request(mock_request)
        
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["reason"] == BlockReason.RATE_LIMIT.value
    
    def test_ip_blocking(self, waf, mock_request):
        """Test IP blocking functionality via critical threat"""
        # Use a command injection pattern that triggers CRITICAL level
        # Pipe command pattern doesn't trigger SQL injection rules
        mock_request.url.__str__ = lambda self: "http://test.com/api/test?file=| ls /tmp"
        mock_request.query_params = {"file": "| ls /tmp"}
        
        # Trigger command injection (critical threat)
        result = waf.analyze_request(mock_request)
        
        assert result is not None
        assert result["threat_level"] == ThreatLevel.CRITICAL.value
        
        # IP should now be blocked
        mock_request.url.__str__ = lambda self: "http://test.com/api/safe"
        mock_request.query_params = {}
        result2 = waf.analyze_request(mock_request)
        assert result2 is not None
        assert result2["reason"] == BlockReason.IP_REPUTATION.value
    
    def test_ip_unblocking(self, waf, mock_request):
        """Test IP unblocking"""
        ip = mock_request.client.host
        waf.blocked_ips.add(ip)
        
        assert waf.unblock_ip(ip) is True
        assert ip not in waf.blocked_ips
        
        # Should return False for non-blocked IP
        assert waf.unblock_ip(ip) is False
    
    def test_waf_stats(self, waf):
        """Test WAF statistics"""
        stats = waf.get_stats()
        
        assert "total_rules" in stats
        assert "blocked_ips" in stats
        assert "rules_by_threat_level" in stats
        assert stats["total_rules"] > 0


class TestWAFMiddleware:
    """Test WAF middleware"""
    
    @pytest.mark.asyncio
    async def test_middleware_allows_safe_requests(self):
        """Test middleware allows safe requests"""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        
        app = FastAPI()
        app.add_middleware(WAFMiddleware)
        
        @app.get("/test")
        def test_endpoint():
            return {"message": "ok"}
        
        client = TestClient(app)
        response = client.get("/test")
        
        assert response.status_code == 200
    
    @pytest.mark.asyncio
    async def test_middleware_blocks_threats(self):
        """Test middleware blocks malicious requests"""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient
        
        app = FastAPI()
        app.add_middleware(WAFMiddleware)
        
        @app.get("/test")
        def test_endpoint():
            return {"message": "ok"}
        
        client = TestClient(app)
        response = client.get("/test?file=| ls /tmp")
        
        assert response.status_code == 403


class TestWAFIntegration:
    """Integration tests for WAF"""
    
    def test_get_waf_engine_singleton(self):
        """Test WAF engine singleton"""
        reset_waf_engine()
        
        engine1 = get_waf_engine()
        engine2 = get_waf_engine()
        
        assert engine1 is engine2
    
    def test_reset_waf_engine(self):
        """Test WAF engine reset"""
        engine1 = get_waf_engine()
        reset_waf_engine()
        engine2 = get_waf_engine()
        
        assert engine1 is not engine2
