"""
Database optimization utilities and query builders.
Provides efficient query construction and connection management.
"""
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Tuple, Union

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class QueryPlan:
    """Query execution plan information."""
    table: str
    operation: str
    filters: List[Dict[str, Any]]
    sort_fields: List[Tuple[str, str]]  # (field, direction)
    limit: Optional[int] = None
    offset: Optional[int] = None
    joins: List[Dict[str, Any]] = None
    
    def __post_init__(self):
        if self.joins is None:
            self.joins = []


class QueryOptimizer:
    """Optimize database queries for better performance."""
    
    # Recommended indexes for common queries
    RECOMMENDED_INDEXES = {
        "apps": [
            ("status", "created_at"),  # For listing apps
            ("slug",),                  # For app detail lookup
            ("category_id", "status"),  # For category filtering
            ("is_featured", "status"),  # For featured apps
        ],
        "app_categories": [
            ("slug",),                  # For category lookup
            ("is_active", "display_order"),  # For category listing
        ],
        "app_reviews": [
            ("app_id", "status"),       # For app reviews
            ("user_id", "created_at"),  # For user review history
        ],
    }
    
    @staticmethod
    def suggest_indexes(table: str, query_pattern: str) -> List[Tuple]:
        """
        Suggest indexes based on query patterns.
        
        Args:
            table: Table name
            query_pattern: Description of query pattern
            
        Returns:
            List of suggested index tuples
        """
        suggestions = []
        
        if table == "apps":
            if "list" in query_pattern or "filter" in query_pattern:
                suggestions.append(("status", "created_at"))
            if "slug" in query_pattern:
                suggestions.append(("slug",))
            if "category" in query_pattern:
                suggestions.append(("category_id", "status"))
        
        return suggestions
    
    @staticmethod
    def optimize_pagination(
        page: int,
        per_page: int,
        max_per_page: int = 100,
    ) -> Tuple[int, int]:
        """
        Optimize pagination parameters.
        
        Args:
            page: Requested page number
            per_page: Requested items per page
            max_per_page: Maximum allowed per page
            
        Returns:
            Tuple of (optimized_page, optimized_per_page)
        """
        # Ensure positive values
        page = max(1, page)
        per_page = max(1, min(per_page, max_per_page))
        
        # Warn about deep pagination
        offset = (page - 1) * per_page
        if offset > 10000:
            logger.warning(
                "Deep pagination detected",
                page=page,
                per_page=per_page,
                offset=offset,
            )
        
        return page, per_page
    
    @staticmethod
    def build_search_query(
        search_term: str,
        fields: List[str],
        exact_match: bool = False,
    ) -> Dict[str, Any]:
        """
        Build optimized search query.
        
        Args:
            search_term: Search term
            fields: Fields to search
            exact_match: Whether to require exact match
            
        Returns:
            Query filter dictionary
        """
        if not search_term or not fields:
            return {}
        
        # Normalize search term
        search_term = search_term.strip().lower()
        
        if exact_match:
            # Use exact match for better performance
            return {
                "or": [
                    {f"{field}.eq": search_term}
                    for field in fields
                ]
            }
        else:
            # Use ilike for partial matches
            return {
                "or": [
                    {f"{field}.ilike": f"%{search_term}%"}
                    for field in fields
                ]
            }
    
    @staticmethod
    def estimate_query_cost(query_plan: QueryPlan) -> Dict[str, Any]:
        """
        Estimate query execution cost.
        
        Args:
            query_plan: Query execution plan
            
        Returns:
            Cost estimation dictionary
        """
        cost = {
            "estimated_rows": 1000,  # Default estimate
            "index_usage": [],
            "warnings": [],
        }
        
        # Check for filters that can use indexes
        for filter_info in query_plan.filters:
            field = filter_info.get("field")
            if field in ["slug", "id", "status", "category_id"]:
                cost["index_usage"].append(field)
        
        # Warn about expensive operations
        if query_plan.offset and query_plan.offset > 1000:
            cost["warnings"].append("Large offset may cause performance issues")
        
        if len(query_plan.sort_fields) > 2:
            cost["warnings"].append("Multiple sort fields may impact performance")
        
        if len(query_plan.joins) > 2:
            cost["warnings"].append("Multiple joins may impact performance")
        
        return cost


class ConnectionPoolManager:
    """Manage database connection pools."""
    
    def __init__(
        self,
        min_connections: int = 5,
        max_connections: int = 20,
        max_idle_time: int = 300,
    ):
        self.min_connections = min_connections
        self.max_connections = max_connections
        self.max_idle_time = max_idle_time
        self._pools: Dict[str, Any] = {}
    
    def get_pool_stats(self) -> Dict[str, Any]:
        """Get connection pool statistics."""
        return {
            "pools": len(self._pools),
            "min_connections": self.min_connections,
            "max_connections": self.max_connections,
        }


class QueryCache:
    """Cache for frequently executed queries."""
    
    def __init__(self, default_ttl: int = 300):
        self._cache: Dict[str, Tuple[Any, float]] = {}
        self._default_ttl = default_ttl
    
    def _make_key(self, query: str, params: Tuple) -> str:
        """Create cache key from query and parameters."""
        import hashlib
        key_data = f"{query}:{hashlib.md5(str(params).encode()).hexdigest()}"
        return key_data
    
    def get(self, query: str, params: Tuple = ()) -> Optional[Any]:
        """Get cached result if available and not expired."""
        import time
        key = self._make_key(query, params)
        
        if key in self._cache:
            result, expiry = self._cache[key]
            if time.time() < expiry:
                return result
            else:
                del self._cache[key]
        
        return None
    
    def set(
        self,
        query: str,
        params: Tuple,
        result: Any,
        ttl: Optional[int] = None,
    ) -> None:
        """Cache query result."""
        import time
        key = self._make_key(query, params)
        expiry = time.time() + (ttl or self._default_ttl)
        self._cache[key] = (result, expiry)
    
    def invalidate(self, table: str) -> int:
        """Invalidate all cached queries for a table."""
        removed = 0
        keys_to_remove = [
            k for k in self._cache.keys()
            if table.lower() in k.lower()
        ]
        for key in keys_to_remove:
            del self._cache[key]
            removed += 1
        
        return removed
    
    def clear(self) -> None:
        """Clear all cached queries."""
        self._cache.clear()
    
    def get_stats(self) -> Dict[str, int]:
        """Get cache statistics."""
        import time
        now = time.time()
        
        total = len(self._cache)
        expired = sum(1 for _, expiry in self._cache.values() if expiry < now)
        
        return {
            "total_entries": total,
            "expired_entries": expired,
            "valid_entries": total - expired,
        }


# Global instances
query_optimizer = QueryOptimizer()
query_cache = QueryCache()
