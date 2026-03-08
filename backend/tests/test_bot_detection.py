"""
Tests for Bot Detection Engine
"""
import pytest
import asyncio
from fastapi import Request, FastAPI
from unittest.mock import MagicMock, AsyncMock

from app.core.bot_detection import (
    BotDetectionEngine,
    BotDetectionMiddleware,
    BotClassification,
    ChallengeType,
    get_bot_engine
)


class TestBotDetectionEngine:
    """Test bot detection engine"""
    
    @pytest.fixture
    def engine(self):
        return BotDetectionEngine()
    
    @pytest.fixture
    def mock_request(self):
        request = MagicMock(spec=Request)
        request.url.path = "/api/marketplace/apps"
        request.method = "GET"
        request.headers = {
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "accept": "text/html,application/xhtml+xml",
            "accept-language": "en-US,en;q=0.9",
            "accept-encoding": "gzip, deflate, br",
        }
        request.client.host = "192.168.1.1"
        return request
    
    def test_detect_good_bots(self, engine):
        """Test detection of known good bots"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Googlebot/2.1 (+http://www.google.com/bot.html)"}
        request.client.host = "66.249.66.1"
        
        profile = engine.analyze_request(request)
        
        assert profile.classification == BotClassification.GOOD_BOT
        assert profile.confidence >= 0.9
        assert profile.challenge_solved is True
    
    def test_detect_bad_bots(self, engine):
        """Test detection of known bad bots"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Scrapy/2.5.0 (+https://scrapy.org)"}
        request.client.host = "192.168.1.1"
        
        profile = engine.analyze_request(request)
        
        assert profile.classification == BotClassification.BAD_BOT
        assert profile.confidence >= 0.9
    
    def test_detect_human_browser(self, engine, mock_request):
        """Test detection of legitimate human browsers"""
        profile = engine.analyze_request(mock_request)
        
        # Should be classified as human or suspicious based on behavior
        assert profile.classification in [BotClassification.HUMAN, BotClassification.SUSPICIOUS]
        assert profile.behavior_score > 0
    
    def test_browser_characteristics_analysis(self, engine):
        """Test browser characteristics analysis"""
        request = MagicMock(spec=Request)
        # Use a comprehensive browser UA with multiple indicators
        request.headers = {
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        
        score = engine._analyze_browser_characteristics(request)
        
        assert score >= 0.4  # Should have decent score for real browser (capped at 0.75)
        assert score <= 1.0  # Should be capped at 1.0
    
    def test_suspicious_user_agent(self, engine):
        """Test detection of suspicious user agents"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "12345"}  # Numeric only
        request.client.host = "192.168.1.1"
        
        profile = engine.analyze_request(request)
        
        # Should have lower confidence
        assert profile.confidence < 0.8
    
    def test_behavior_rate_analysis(self, engine):
        """Test behavior rate analysis"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Test Browser"}
        request.client.host = "192.168.1.1"
        
        # First request should have decent score
        score1 = engine._analyze_behavior("192.168.1.1")
        assert score1 >= 0.5
    
    def test_challenge_generation_for_suspicious(self, engine):
        """Test challenge generation for suspicious traffic"""
        # Create a suspicious profile
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Mozilla/5.0"}  # Minimal UA
        request.client.host = "192.168.1.1"
        
        profile = engine.analyze_request(request)
        challenge_type, challenge_data = engine.generate_challenge(profile)
        
        # Should return some type of challenge for suspicious traffic
        assert challenge_type is not None
        assert isinstance(challenge_type, ChallengeType)
    
    def test_challenge_generation_for_good_bot(self, engine):
        """Test challenge generation for good bot traffic"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Googlebot/2.1 (+http://www.google.com/bot.html)"}
        request.client.host = "66.249.66.1"
        
        profile = engine.analyze_request(request)
        challenge_type, challenge_data = engine.generate_challenge(profile)
        
        # Good bots should get NONE challenge
        assert challenge_type == ChallengeType.NONE
    
    def test_profile_caching(self, engine, mock_request):
        """Test that profiles are cached"""
        profile1 = engine.analyze_request(mock_request)
        profile2 = engine.analyze_request(mock_request)
        
        # Should return cached profile
        assert profile1.fingerprint == profile2.fingerprint
    
    def test_get_bot_engine_singleton(self):
        """Test that get_bot_engine returns singleton"""
        engine1 = get_bot_engine()
        engine2 = get_bot_engine()
        
        assert engine1 is engine2


class TestBotDetectionMiddleware:
    """Test bot detection middleware"""
    
    @pytest.fixture
    def app(self):
        return FastAPI()
    
    @pytest.fixture
    def middleware(self, app):
        return BotDetectionMiddleware(app)
    
    @pytest.fixture
    def mock_request(self):
        request = MagicMock(spec=Request)
        request.url.path = "/api/marketplace/apps"
        request.method = "GET"
        request.headers = {
            "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
        }
        request.client.host = "192.168.1.1"
        return request
    
    @pytest.mark.asyncio
    async def test_human_request_allowed(self, middleware, mock_request):
        """Test that human requests are allowed"""
        call_next = AsyncMock()
        call_next.return_value = MagicMock()
        call_next.return_value.headers = {}
        
        response = await middleware.dispatch(mock_request, call_next)
        
        assert response is not None
        call_next.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_good_bot_allowed(self, middleware):
        """Test that good bots are allowed"""
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Googlebot/2.1 (+http://www.google.com/bot.html)"}
        request.client.host = "66.249.66.1"
        
        call_next = AsyncMock()
        call_next.return_value = MagicMock()
        call_next.return_value.headers = {}
        
        response = await middleware.dispatch(request, call_next)
        
        assert response is not None
        call_next.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_bad_bot_blocked(self, middleware):
        """Test that bad bots are blocked"""
        from fastapi import HTTPException
        request = MagicMock(spec=Request)
        request.url.path = "/"
        request.method = "GET"
        request.headers = {"user-agent": "Scrapy/2.5.0"}
        request.client.host = "192.168.1.1"
        
        call_next = AsyncMock()
        
        with pytest.raises(HTTPException) as exc_info:
            await middleware.dispatch(request, call_next)
        
        assert exc_info.value.status_code == 403
        call_next.assert_not_called()
