"""
Tests for Analytics Service
"""
import pytest
from datetime import datetime, timedelta
from unittest.mock import MagicMock, AsyncMock, patch

from app.services.analytics_service import (
    AnalyticsService,
    get_analytics_service,
    _cache_key_analytics_search,
)


class TestAnalyticsService:
    """Test AnalyticsService class"""
    
    @pytest.fixture
    def mock_supabase(self):
        """Create mock Supabase client"""
        mock = MagicMock()
        mock.table = MagicMock(return_value=mock)
        mock.insert = MagicMock(return_value=mock)
        mock.select = MagicMock(return_value=mock)
        mock.gte = MagicMock(return_value=mock)
        mock.execute = MagicMock(return_value=MagicMock(data=[]))
        return mock
    
    @pytest.fixture
    def mock_cache(self):
        """Create mock cache"""
        cache = AsyncMock()
        cache.get = AsyncMock(return_value=None)
        cache.set = AsyncMock(return_value=True)
        return cache
    
    @pytest.fixture
    def analytics_service(self, mock_supabase, mock_cache):
        """Create analytics service with mocked dependencies"""
        return AnalyticsService(supabase_client=mock_supabase, cache=mock_cache)
    
    @pytest.mark.asyncio
    async def test_track_search_success(self, analytics_service, mock_supabase):
        """Test successful search tracking"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        result = await analytics_service.track_search(
            query="test app",
            filters={"category": "productivity"},
            results_count=10,
            user_id="user123",
            session_id="session456",
            response_time_ms=150,
        )
        
        assert result is True
        mock_supabase.table.assert_called_with("search_analytics")
        mock_supabase.insert.assert_called_once()
        insert_data = mock_supabase.insert.call_args[0][0]
        assert insert_data["query"] == "test app"
        assert insert_data["results_count"] == 10
        assert insert_data["user_id"] == "user123"
    
    @pytest.mark.asyncio
    async def test_track_search_normalizes_query(self, analytics_service, mock_supabase):
        """Test that search query is normalized (lowercase and trimmed)"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        await analytics_service.track_search(
            query="  TEST APP  ",
            filters={},
            results_count=5,
        )
        
        insert_data = mock_supabase.insert.call_args[0][0]
        assert insert_data["query"] == "test app"
    
    @pytest.mark.asyncio
    async def test_track_search_truncates_long_query(self, analytics_service, mock_supabase):
        """Test that long queries are truncated to 200 chars"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        long_query = "a" * 300
        await analytics_service.track_search(
            query=long_query,
            filters={},
            results_count=5,
        )
        
        insert_data = mock_supabase.insert.call_args[0][0]
        assert len(insert_data["query"]) == 200
    
    @pytest.mark.asyncio
    async def test_track_search_handles_exception(self, analytics_service, mock_supabase):
        """Test that track_search handles exceptions gracefully"""
        mock_supabase.table.side_effect = Exception("DB Error")
        
        result = await analytics_service.track_search(
            query="test",
            filters={},
            results_count=5,
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_track_search_result_click_success(self, analytics_service, mock_supabase):
        """Test successful search result click tracking"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        result = await analytics_service.track_search_result_click(
            query="test app",
            app_id="app123",
            position=3,
            user_id="user123",
            session_id="session456",
        )
        
        assert result is True
        mock_supabase.table.assert_called_with("search_clicks")
        insert_data = mock_supabase.insert.call_args[0][0]
        assert insert_data["app_id"] == "app123"
        assert insert_data["position"] == 3
    
    @pytest.mark.asyncio
    async def test_track_search_result_click_handles_exception(self, analytics_service, mock_supabase):
        """Test that track_search_result_click handles exceptions"""
        mock_supabase.table.side_effect = Exception("DB Error")
        
        result = await analytics_service.track_search_result_click(
            query="test",
            app_id="app123",
            position=1,
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_submit_feedback_success(self, analytics_service, mock_supabase):
        """Test successful feedback submission"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        result = await analytics_service.submit_feedback(
            feedback_type="bug",
            content="This is a bug report",
            rating=4,
            page_url="/apps",
            user_id="user123",
            metadata={"browser": "Chrome"},
        )
        
        assert result is True
        mock_supabase.table.assert_called_with("user_feedback")
        insert_data = mock_supabase.insert.call_args[0][0]
        assert insert_data["feedback_type"] == "bug"
        assert insert_data["rating"] == 4
        assert insert_data["status"] == "new"
    
    @pytest.mark.asyncio
    async def test_submit_feedback_invalid_rating(self, analytics_service, mock_supabase):
        """Test that invalid ratings are handled"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        # Rating too high
        await analytics_service.submit_feedback(
            feedback_type="general",
            content="Test",
            rating=10,
        )
        
        insert_data = mock_supabase.insert.call_args[0][0]
        assert "rating" not in insert_data or insert_data["rating"] is None
        
        # Rating too low
        await analytics_service.submit_feedback(
            feedback_type="general",
            content="Test",
            rating=0,
        )
        
        insert_data = mock_supabase.insert.call_args[0][0]
        assert "rating" not in insert_data or insert_data["rating"] is None
    
    @pytest.mark.asyncio
    async def test_submit_feedback_truncates_content(self, analytics_service, mock_supabase):
        """Test that long feedback content is truncated"""
        mock_supabase.execute.return_value = MagicMock(data=[{"id": 1}])
        
        long_content = "a" * 10000
        await analytics_service.submit_feedback(
            feedback_type="feature",
            content=long_content,
        )
        
        insert_data = mock_supabase.insert.call_args[0][0]
        assert len(insert_data["content"]) == 5000
    
    @pytest.mark.asyncio
    async def test_submit_feedback_handles_exception(self, analytics_service, mock_supabase):
        """Test that submit_feedback handles exceptions"""
        mock_supabase.table.side_effect = Exception("DB Error")
        
        result = await analytics_service.submit_feedback(
            feedback_type="bug",
            content="Test",
        )
        
        assert result is False
    
    @pytest.mark.asyncio
    async def test_get_search_analytics_from_cache(self, analytics_service, mock_cache):
        """Test getting analytics from cache"""
        cached_data = {
            "period_days": 30,
            "total_searches": 100,
            "unique_queries": 50,
        }
        mock_cache.get.return_value = cached_data
        
        result = await analytics_service.get_search_analytics(days=30, limit=100)
        
        assert result == cached_data
        mock_cache.get.assert_called_once_with("analytics:search:30:100")
    
    @pytest.mark.asyncio
    async def test_get_search_analytics_from_db(self, analytics_service, mock_supabase, mock_cache):
        """Test getting analytics from database"""
        mock_supabase.execute.return_value = MagicMock(data=[
            {"query": "app1", "filters": '{"category": "prod"}', "results_count": 10},
            {"query": "app1", "filters": None, "results_count": 5},
            {"query": "app2", "filters": '{"sort": "name"}', "results_count": 0},
            {"query": "app2", "filters": None, "results_count": 0},
        ])
        
        result = await analytics_service.get_search_analytics(days=30, limit=100)
        
        assert result["period_days"] == 30
        assert result["total_searches"] == 4
        assert result["unique_queries"] == 2
        assert len(result["top_queries"]) == 2
        assert result["top_queries"][0]["query"] == "app1"
        assert result["top_queries"][0]["count"] == 2
        assert "filter_usage" in result
        assert "zero_results_queries" in result
        mock_cache.set.assert_called_once()
    
    @pytest.mark.asyncio
    async def test_get_search_analytics_handles_exception(self, analytics_service, mock_supabase):
        """Test that get_search_analytics handles exceptions"""
        mock_supabase.table.side_effect = Exception("DB Error")
        
        result = await analytics_service.get_search_analytics(days=30)
        
        assert result["period_days"] == 30
        assert result["total_searches"] == 0
        assert "error" in result
    
    @pytest.mark.asyncio
    async def test_get_feedback_stats_success(self, analytics_service, mock_supabase):
        """Test getting feedback statistics"""
        mock_supabase.execute.return_value = MagicMock(data=[
            {"feedback_type": "bug", "rating": 5, "status": "new"},
            {"feedback_type": "bug", "rating": 3, "status": "resolved"},
            {"feedback_type": "feature", "rating": 4, "status": "new"},
            {"feedback_type": "general", "rating": None, "status": "in_progress"},
        ])
        
        result = await analytics_service.get_feedback_stats(days=30)
        
        assert result["period_days"] == 30
        assert result["total_feedback"] == 4
        assert result["average_rating"] == 4.0  # (5+3+4)/3
        assert result["by_type"]["bug"] == 2
        assert result["by_type"]["feature"] == 1
        assert result["by_status"]["new"] == 2
    
    @pytest.mark.asyncio
    async def test_get_feedback_stats_handles_exception(self, analytics_service, mock_supabase):
        """Test that get_feedback_stats handles exceptions"""
        mock_supabase.table.side_effect = Exception("DB Error")
        
        result = await analytics_service.get_feedback_stats(days=30)
        
        assert "error" in result
    
    @pytest.mark.asyncio
    async def test_update_trending_searches(self, analytics_service, mock_cache):
        """Test updating trending searches"""
        mock_cache.get.return_value = {"existing": 5}
        
        await analytics_service._update_trending_searches("new query")
        
        mock_cache.set.assert_called_once()
        cache_data = mock_cache.set.call_args[0][1]
        assert "existing" in cache_data
        assert "new query" in cache_data
    
    @pytest.mark.asyncio
    async def test_update_trending_searches_limits_to_20(self, analytics_service, mock_cache):
        """Test that trending searches are limited to top 20"""
        existing = {f"query_{i}": i for i in range(25)}
        mock_cache.get.return_value = existing
        
        await analytics_service._update_trending_searches("new query")
        
        cache_data = mock_cache.set.call_args[0][1]
        assert len(cache_data) == 20
    
    @pytest.mark.asyncio
    async def test_get_trending_searches_success(self, analytics_service, mock_cache):
        """Test getting trending searches"""
        mock_cache.get.return_value = {
            "app1": 100,
            "app2": 50,
            "app3": 75,
        }
        
        result = await analytics_service.get_trending_searches(limit=2)
        
        assert len(result) == 2
        assert result[0]["query"] == "app1"
        assert result[0]["count"] == 100
        assert result[1]["query"] == "app3"
    
    @pytest.mark.asyncio
    async def test_get_trending_searches_handles_exception(self, analytics_service, mock_cache):
        """Test that get_trending_searches handles exceptions"""
        mock_cache.get.side_effect = Exception("Cache Error")
        
        result = await analytics_service.get_trending_searches()
        
        assert result == []


class TestCacheKeyFunction:
    """Test cache key generation function"""
    
    def test_cache_key_format(self):
        """Test cache key format"""
        key = _cache_key_analytics_search(30, 100)
        assert key == "analytics:search:30:100"
    
    def test_cache_key_unique_for_params(self):
        """Test that different params produce different keys"""
        key1 = _cache_key_analytics_search(30, 100)
        key2 = _cache_key_analytics_search(7, 50)
        assert key1 != key2


class TestGetAnalyticsService:
    """Test get_analytics_service dependency"""
    
    def test_returns_analytics_service(self):
        """Test that get_analytics_service returns an AnalyticsService instance"""
        service = get_analytics_service()
        assert isinstance(service, AnalyticsService)
