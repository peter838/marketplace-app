"""
Analytics service for search and user behavior tracking.

Provides data processing, aggregation, and reporting for:
- Search queries and filters
- Result clicks and engagement
- User feedback collection
"""
from datetime import datetime, timedelta
from typing import Optional
from collections import defaultdict
import json

from app.db.supabase import get_supabase_client
from app.core.cache import get_cache
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


def get_analytics_service():
    """Dependency to get analytics service."""
    return AnalyticsService()


def _cache_key_analytics_search(days: int, limit: int) -> str:
    """Generate cache key for search analytics."""
    return f"analytics:search:{days}:{limit}"


class AnalyticsService:
    """Service for analytics data processing and storage."""

    def __init__(self, supabase_client=None, cache=None):
        """Initialize with optional supabase client and cache for testing."""
        self._supabase = supabase_client
        self._cache = cache

    def _get_db(self):
        """Get supabase client - uses injected client or global."""
        if self._supabase is not None:
            return self._supabase
        return get_supabase_client()

    def _get_cache(self):
        """Get cache backend."""
        if self._cache is not None:
            return self._cache
        return get_cache()

    async def track_search(
        self,
        query: str,
        filters: dict,
        results_count: int,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        response_time_ms: Optional[int] = None,
    ) -> bool:
        """
        Track a search query event.
        
        Args:
            query: The search query string
            filters: Applied filters (category, sort, etc.)
            results_count: Number of results returned
            user_id: Optional user identifier
            session_id: Optional session identifier
            response_time_ms: Search response time in milliseconds
        
        Returns:
            True if tracked successfully
        """
        try:
            db = self._get_db()
            
            data = {
                "query": query.strip().lower()[:200],  # Normalize and limit
                "filters": json.dumps(filters) if filters else None,
                "results_count": results_count,
                "user_id": user_id,
                "session_id": session_id,
                "response_time_ms": response_time_ms,
                "created_at": datetime.utcnow().isoformat(),
            }
            
            # Remove None values
            data = {k: v for k, v in data.items() if v is not None}
            
            db.table("search_analytics").insert(data).execute()
            
            # Update trending searches cache
            await self._update_trending_searches(query)
            
            logger.debug("Search tracked", query=query, results=results_count)
            return True
            
        except Exception as e:
            logger.error("Failed to track search", error=str(e), query=query)
            return False

    async def track_search_result_click(
        self,
        query: str,
        app_id: str,
        position: int,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
    ) -> bool:
        """
        Track when a user clicks a search result.
        
        Args:
            query: The original search query
            app_id: ID of the clicked app
            position: Position in results (1-indexed)
            user_id: Optional user identifier
            session_id: Optional session identifier
        
        Returns:
            True if tracked successfully
        """
        try:
            db = self._get_db()
            
            data = {
                "query": query.strip().lower()[:200],
                "app_id": app_id,
                "position": position,
                "user_id": user_id,
                "session_id": session_id,
                "clicked_at": datetime.utcnow().isoformat(),
            }
            
            data = {k: v for k, v in data.items() if v is not None}
            
            db.table("search_clicks").insert(data).execute()
            
            logger.debug("Search click tracked", query=query, app_id=app_id, position=position)
            return True
            
        except Exception as e:
            logger.error("Failed to track search click", error=str(e), query=query)
            return False

    async def submit_feedback(
        self,
        feedback_type: str,
        content: str,
        rating: Optional[int] = None,
        page_url: Optional[str] = None,
        user_id: Optional[str] = None,
        metadata: Optional[dict] = None,
    ) -> bool:
        """
        Submit user feedback.
        
        Args:
            feedback_type: Type of feedback (bug, feature, general)
            content: Feedback content
            rating: Optional rating (1-5)
            page_url: Optional page URL where feedback was submitted
            user_id: Optional user identifier
            metadata: Optional additional metadata
        
        Returns:
            True if submitted successfully
        """
        try:
            db = self._get_db()
            
            # Validate rating
            if rating is not None and not (1 <= rating <= 5):
                rating = None
            
            data = {
                "feedback_type": feedback_type,
                "content": content.strip()[:5000],  # Limit content length
                "rating": rating,
                "page_url": page_url,
                "user_id": user_id,
                "metadata": json.dumps(metadata) if metadata else None,
                "status": "new",
                "created_at": datetime.utcnow().isoformat(),
            }
            
            data = {k: v for k, v in data.items() if v is not None}
            
            db.table("user_feedback").insert(data).execute()
            
            logger.info("Feedback submitted", type=feedback_type, rating=rating)
            return True
            
        except Exception as e:
            logger.error("Failed to submit feedback", error=str(e))
            return False

    async def get_search_analytics(
        self,
        days: int = 30,
        limit: int = 100,
    ) -> dict:
        """
        Get aggregated search analytics.
        
        Args:
            days: Number of days to analyze
            limit: Maximum number of results
        
        Returns:
            Analytics data dictionary
        """
        cache_key_str = _cache_key_analytics_search(days, limit)
        cache = self._get_cache()
        
        # Try cache
        cached = await cache.get(cache_key_str)
        if cached:
            return cached
        
        try:
            db = self._get_db()
            since = (datetime.utcnow() - timedelta(days=days)).isoformat()
            
            # Get search stats
            search_response = db.table("search_analytics").select(
                "*"
            ).gte("created_at", since).execute()
            
            searches = search_response.data or []
            
            # Aggregate data
            total_searches = len(searches)
            unique_queries = set(s["query"] for s in searches)
            
            # Top queries
            query_counts = defaultdict(int)
            for s in searches:
                query_counts[s["query"]] += 1
            
            top_queries = [
                {"query": q, "count": c}
                for q, c in sorted(query_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            ]
            
            # Filter usage
            filter_usage = defaultdict(int)
            for s in searches:
                if s.get("filters"):
                    try:
                        filters = json.loads(s["filters"])
                        for key in filters.keys():
                            filter_usage[key] += 1
                    except json.JSONDecodeError:
                        pass
            
            # Average results count
            avg_results = sum(s.get("results_count", 0) for s in searches) / max(len(searches), 1)
            
            # Zero results queries
            zero_results = [s["query"] for s in searches if s.get("results_count", 0) == 0]
            zero_results_counts = defaultdict(int)
            for q in zero_results:
                zero_results_counts[q] += 1
            
            top_zero_results = [
                {"query": q, "count": c}
                for q, c in sorted(zero_results_counts.items(), key=lambda x: x[1], reverse=True)[:10]
            ]
            
            result = {
                "period_days": days,
                "total_searches": total_searches,
                "unique_queries": len(unique_queries),
                "average_results_count": round(avg_results, 2),
                "top_queries": top_queries,
                "filter_usage": dict(filter_usage),
                "zero_results_queries": top_zero_results,
                "generated_at": datetime.utcnow().isoformat(),
            }
            
            # Cache for 1 hour
            await cache.set(cache_key_str, result, ttl=3600)
            
            return result
            
        except Exception as e:
            logger.error("Failed to get search analytics", error=str(e))
            return {
                "period_days": days,
                "total_searches": 0,
                "unique_queries": 0,
                "error": str(e),
            }

    async def get_feedback_stats(
        self,
        days: int = 30,
    ) -> dict:
        """
        Get feedback statistics.
        
        Args:
            days: Number of days to analyze
        
        Returns:
            Feedback statistics dictionary
        """
        try:
            db = self._get_db()
            since = (datetime.utcnow() - timedelta(days=days)).isoformat()
            
            response = db.table("user_feedback").select(
                "*"
            ).gte("created_at", since).execute()
            
            feedbacks = response.data or []
            
            # By type
            by_type = defaultdict(int)
            for f in feedbacks:
                by_type[f.get("feedback_type", "unknown")] += 1
            
            # By rating
            ratings = [f.get("rating") for f in feedbacks if f.get("rating")]
            avg_rating = sum(ratings) / len(ratings) if ratings else 0
            
            # By status
            by_status = defaultdict(int)
            for f in feedbacks:
                by_status[f.get("status", "unknown")] += 1
            
            return {
                "period_days": days,
                "total_feedback": len(feedbacks),
                "average_rating": round(avg_rating, 2),
                "by_type": dict(by_type),
                "by_status": dict(by_status),
                "rating_distribution": {
                    str(r): ratings.count(r) for r in range(1, 6) if r in ratings
                },
            }
            
        except Exception as e:
            logger.error("Failed to get feedback stats", error=str(e))
            return {"error": str(e)}

    async def _update_trending_searches(self, query: str) -> None:
        """Update trending searches in cache."""
        try:
            cache = self._get_cache()
            cache_key_str = "trending:searches"
            
            # Get current trending
            trending = await cache.get(cache_key_str) or {}
            
            # Update count
            query_lower = query.strip().lower()
            trending[query_lower] = trending.get(query_lower, 0) + 1
            
            # Keep only top 20
            trending = dict(
                sorted(trending.items(), key=lambda x: x[1], reverse=True)[:20]
            )
            
            # Cache for 1 hour
            await cache.set(cache_key_str, trending, ttl=3600)
            
        except Exception as e:
            logger.error("Failed to update trending searches", error=str(e))

    async def get_trending_searches(self, limit: int = 10) -> list[dict]:
        """Get trending search queries."""
        try:
            cache = self._get_cache()
            cache_key_str = "trending:searches"
            
            trending = await cache.get(cache_key_str) or {}
            
            return [
                {"query": q, "count": c}
                for q, c in sorted(trending.items(), key=lambda x: x[1], reverse=True)[:limit]
            ]
            
        except Exception as e:
            logger.error("Failed to get trending searches", error=str(e))
            return []
