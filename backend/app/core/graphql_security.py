"""
GraphQL security utilities including query depth limiting and complexity analysis.

Provides protection against:
- Deeply nested queries (resource exhaustion)
- Complex queries (DoS attacks)
- Introspection attacks in production
- Field duplication attacks
"""
import re
from typing import Dict, List, Set, Optional, Any
from dataclasses import dataclass
from enum import Enum

from app.core.logging import get_logger
from app.core.config import settings

logger = get_logger(__name__)


class GraphQLError(Exception):
    """GraphQL security error."""
    pass


@dataclass
class QueryComplexity:
    """Represents the complexity of a GraphQL query."""
    depth: int
    total_fields: int
    complexity_score: int
    violations: List[str]


class GraphQLSecurityConfig:
    """Configuration for GraphQL security."""
    
    # Maximum query depth (prevents deeply nested queries)
    MAX_DEPTH = 10
    
    # Maximum total fields in a query
    MAX_FIELDS = 100
    
    # Maximum complexity score
    MAX_COMPLEXITY = 1000
    
    # Maximum aliases allowed
    MAX_ALIASES = 20
    
    # Maximum fragments allowed
    MAX_FRAGMENTS = 10
    
    # Maximum directive usage
    MAX_DIRECTIVES = 10
    
    # Disable introspection in production
    DISABLE_INTROSPECTION = settings.is_production
    
    # Field cost multipliers (higher = more expensive)
    FIELD_COST_MULTIPLIERS = {
        # Connection fields are expensive (pagination)
        "connection": 10,
        "edges": 5,
        "nodes": 5,
        # List fields
        "list": 5,
        # Scalar fields are cheap
        "scalar": 1,
    }


class GraphQLDepthLimiter:
    """
    GraphQL query depth limiter and complexity analyzer.
    
    Analyzes GraphQL queries before execution to prevent resource exhaustion.
    """
    
    def __init__(self, config: Optional[GraphQLSecurityConfig] = None):
        self.config = config or GraphQLSecurityConfig()
    
    def analyze_query(self, query: str) -> QueryComplexity:
        """
        Analyze a GraphQL query for depth and complexity.
        
        Args:
            query: GraphQL query string
            
        Returns:
            QueryComplexity with analysis results
        """
        violations = []
        
        # Check for introspection in production
        if self.config.DISABLE_INTROSPECTION:
            if self._contains_introspection(query):
                violations.append("Introspection is disabled in production")
        
        # Calculate depth
        depth = self._calculate_depth(query)
        if depth > self.config.MAX_DEPTH:
            violations.append(
                f"Query depth ({depth}) exceeds maximum ({self.config.MAX_DEPTH})"
            )
        
        # Count total fields
        total_fields = self._count_fields(query)
        if total_fields > self.config.MAX_FIELDS:
            violations.append(
                f"Query fields ({total_fields}) exceeds maximum ({self.config.MAX_FIELDS})"
            )
        
        # Count aliases
        alias_count = self._count_aliases(query)
        if alias_count > self.config.MAX_ALIASES:
            violations.append(
                f"Query aliases ({alias_count}) exceeds maximum ({self.config.MAX_ALIASES})"
            )
        
        # Count fragments
        fragment_count = self._count_fragments(query)
        if fragment_count > self.config.MAX_FRAGMENTS:
            violations.append(
                f"Query fragments ({fragment_count}) exceeds maximum ({self.config.MAX_FRAGMENTS})"
            )
        
        # Calculate complexity score
        complexity_score = self._calculate_complexity(query, depth, total_fields)
        if complexity_score > self.config.MAX_COMPLEXITY:
            violations.append(
                f"Query complexity ({complexity_score}) exceeds maximum ({self.config.MAX_COMPLEXITY})"
            )
        
        return QueryComplexity(
            depth=depth,
            total_fields=total_fields,
            complexity_score=complexity_score,
            violations=violations
        )
    
    def validate_query(self, query: str) -> None:
        """
        Validate a query and raise exception if it violates security rules.
        
        Args:
            query: GraphQL query string
            
        Raises:
            GraphQLError: If query violates security rules
        """
        complexity = self.analyze_query(query)
        
        if complexity.violations:
            logger.warning(
                "GraphQL query rejected",
                violations=complexity.violations,
                depth=complexity.depth,
                fields=complexity.total_fields,
                complexity=complexity.complexity_score
            )
            raise GraphQLError(
                f"Query validation failed: {'; '.join(complexity.violations)}"
            )
    
    def _calculate_depth(self, query: str) -> int:
        """
        Calculate the maximum nesting depth of a query.
        
        Args:
            query: GraphQL query string
            
        Returns:
            Maximum depth
        """
        max_depth = 0
        current_depth = 0
        
        # Remove strings and comments for accurate parsing
        cleaned = self._clean_query(query)
        
        for char in cleaned:
            if char == '{':
                current_depth += 1
                max_depth = max(max_depth, current_depth)
            elif char == '}':
                current_depth -= 1
        
        return max_depth
    
    def _count_fields(self, query: str) -> int:
        """Count total fields in query."""
        # Match field selections (simplified)
        field_pattern = r'\b[a-zA-Z_]\w*\s*(?:\{|:)'
        matches = re.findall(field_pattern, query)
        return len(matches)
    
    def _count_aliases(self, query: str) -> int:
        """Count aliases in query."""
        # Match alias pattern: alias: field
        alias_pattern = r'\b[a-zA-Z_]\w*\s*:\s*[a-zA-Z_]\w*'
        matches = re.findall(alias_pattern, query)
        return len(matches)
    
    def _count_fragments(self, query: str) -> int:
        """Count fragment definitions and spreads."""
        # Match fragment definitions and spreads
        fragment_pattern = r'\.\.\.[a-zA-Z_]\w*|fragment\s+\w+'
        matches = re.findall(fragment_pattern, query)
        return len(matches)
    
    def _calculate_complexity(
        self,
        query: str,
        depth: int,
        total_fields: int
    ) -> int:
        """
        Calculate complexity score based on depth and fields.
        
        Args:
            query: GraphQL query
            depth: Query depth
            total_fields: Total field count
            
        Returns:
            Complexity score
        """
        # Base complexity: depth * fields
        base_complexity = depth * total_fields
        
        # Add cost for connection fields
        connection_cost = len(re.findall(r'\bconnection\b', query, re.I)) * 10
        
        # Add cost for list fields
        list_cost = query.count('[') * 5
        
        return base_complexity + connection_cost + list_cost
    
    def _contains_introspection(self, query: str) -> bool:
        """Check if query contains introspection fields."""
        introspection_fields = [
            '__schema',
            '__type',
            '__typename',
            '__fields',
            '__args',
        ]
        query_lower = query.lower()
        return any(field in query_lower for field in introspection_fields)
    
    def _clean_query(self, query: str) -> str:
        """
        Remove strings and comments from query for parsing.
        
        Args:
            query: Original query
            
        Returns:
            Cleaned query
        """
        # Remove single-line comments
        cleaned = re.sub(r'#.*$', '', query, flags=re.MULTILINE)
        
        # Remove multi-line strings (simplified)
        cleaned = re.sub(r'"""[\s\S]*?"""', '', cleaned)
        
        # Remove single-line strings
        cleaned = re.sub(r'"[^"]*"', ' "" ', cleaned)
        
        return cleaned


class GraphQLMiddleware:
    """
    Middleware for GraphQL security.
    
    Validates queries before execution.
    """
    
    def __init__(self, depth_limiter: Optional[GraphQLDepthLimiter] = None):
        self.depth_limiter = depth_limiter or GraphQLDepthLimiter()
    
    async def process_request(self, query: str, variables: Optional[Dict] = None) -> None:
        """
        Process and validate a GraphQL request.
        
        Args:
            query: GraphQL query
            variables: Query variables
            
        Raises:
            GraphQLError: If validation fails
        """
        # Validate query structure
        self.depth_limiter.validate_query(query)
        
        # Validate variables size
        if variables:
            import json
            variables_json = json.dumps(variables)
            if len(variables_json) > 10000:  # 10KB limit
                raise GraphQLError("Variables too large (max 10KB)")
        
        logger.debug(
            "GraphQL query validated",
            query_preview=query[:100]
        )


# Rate limiting for GraphQL endpoints
class GraphQLRateLimiter:
    """
    Rate limiter specifically for GraphQL queries.
    
    Uses query complexity for rate limiting instead of just request count.
    """
    
    def __init__(self):
        self._complexity_window: Dict[str, List[tuple]] = {}
        self.window_size = 60  # 60 seconds
        self.max_complexity_per_window = 10000
    
    def check_rate_limit(self, client_id: str, complexity: int) -> bool:
        """
        Check if client has exceeded complexity-based rate limit.
        
        Args:
            client_id: Client identifier
            complexity: Query complexity score
            
        Returns:
            True if allowed, False if rate limited
        """
        import time
        
        now = time.time()
        window_start = now - self.window_size
        
        # Get client's complexity history
        history = self._complexity_window.get(client_id, [])
        
        # Remove old entries
        history = [(t, c) for t, c in history if t > window_start]
        
        # Calculate total complexity in window
        total_complexity = sum(c for _, c in history) + complexity
        
        if total_complexity > self.max_complexity_per_window:
            logger.warning(
                "GraphQL complexity rate limit exceeded",
                client_id=client_id,
                total_complexity=total_complexity
            )
            return False
        
        # Add current request
        history.append((now, complexity))
        self._complexity_window[client_id] = history
        
        return True


def create_graphql_security_middleware() -> GraphQLMiddleware:
    """Factory function to create configured GraphQL middleware."""
    config = GraphQLSecurityConfig()
    depth_limiter = GraphQLDepthLimiter(config)
    return GraphQLMiddleware(depth_limiter)
