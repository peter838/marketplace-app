"""
Search Autocomplete and Suggestions System

Provides intelligent search autocomplete with:
- Prefix matching
- Fuzzy matching for typos
- Popularity-based ranking
- Personalization support
- Cache-friendly architecture
"""
import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict
import heapq

from app.core.logging import get_logger

logger = get_logger(__name__)


@dataclass
class AutocompleteResult:
    """Result of autocomplete query."""
    query: str
    display_text: str
    category: Optional[str]
    score: float
    metadata: Dict[str, Any]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "query": self.query,
            "display_text": self.display_text,
            "category": self.category,
            "score": self.score,
            "metadata": self.metadata,
        }


@dataclass
class SearchSuggestion:
    """A search suggestion with metadata."""
    text: str
    category: Optional[str]
    popularity: int
    last_searched: Optional[datetime]
    tags: Set[str]
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "text": self.text,
            "category": self.category,
            "popularity": self.popularity,
            "last_searched": self.last_searched.isoformat() if self.last_searched else None,
            "tags": list(self.tags),
        }


class TrieNode:
    """Node in the autocomplete trie."""
    
    def __init__(self):
        self.children: Dict[str, 'TrieNode'] = {}
        self.is_end = False
        self.suggestions: List[SearchSuggestion] = []
        self.max_suggestions = 10
    
    def add_suggestion(self, suggestion: SearchSuggestion) -> None:
        """Add a suggestion to this node."""
        self.suggestions.append(suggestion)
        # Keep only top suggestions by popularity
        self.suggestions.sort(key=lambda s: s.popularity, reverse=True)
        self.suggestions = self.suggestions[:self.max_suggestions]


class SearchAutocomplete:
    """
    Search autocomplete system with intelligent suggestions.
    
    Features:
    - Prefix-based autocomplete
    - Fuzzy matching for typos
    - Popularity-based ranking
    - Category filtering
    - Recent search history
    - Trending searches
    """
    
    def __init__(
        self,
        storage_backend=None,
        max_results: int = 10,
        min_query_length: int = 2,
        enable_fuzzy: bool = True,
        fuzzy_threshold: float = 0.7,
    ):
        self._storage = storage_backend
        self._max_results = max_results
        self._min_query_length = min_query_length
        self._enable_fuzzy = enable_fuzzy
        self._fuzzy_threshold = fuzzy_threshold
        
        # In-memory index
        self._trie_root = TrieNode()
        self._suggestions: Dict[str, SearchSuggestion] = {}
        self._category_index: Dict[str, Set[str]] = defaultdict(set)
        
        # Recent and trending
        self._recent_searches: List[Tuple[str, datetime]] = []
        self._trending: Dict[str, int] = defaultdict(int)
        self._trending_window = timedelta(hours=24)
    
    def add_suggestion(
        self,
        text: str,
        category: Optional[str] = None,
        popularity: int = 0,
        tags: Optional[Set[str]] = None,
    ) -> None:
        """
        Add a suggestion to the autocomplete index.
        
        Args:
            text: The suggestion text
            category: Optional category (e.g., "app", "category")
            popularity: Base popularity score
            tags: Optional tags for filtering
        """
        text_lower = text.lower().strip()
        
        if len(text_lower) < self._min_query_length:
            return
        
        # Create or update suggestion
        if text_lower in self._suggestions:
            suggestion = self._suggestions[text_lower]
            suggestion.popularity = max(suggestion.popularity, popularity)
            suggestion.category = category or suggestion.category
            if tags:
                suggestion.tags.update(tags)
        else:
            suggestion = SearchSuggestion(
                text=text_lower,
                category=category,
                popularity=popularity,
                last_searched=None,
                tags=tags or set(),
            )
            self._suggestions[text_lower] = suggestion
            
            # Add to trie
            self._add_to_trie(text_lower, suggestion)
            
            # Add to category index
            if category:
                self._category_index[category].add(text_lower)
        
        logger.debug("Added suggestion", text=text_lower, category=category)
    
    def _add_to_trie(self, text: str, suggestion: SearchSuggestion) -> None:
        """Add a suggestion to the trie structure."""
        node = self._trie_root
        
        for char in text:
            if char not in node.children:
                node.children[char] = TrieNode()
            node = node.children[char]
            node.add_suggestion(suggestion)
        
        node.is_end = True
    
    def search(
        self,
        query: str,
        category: Optional[str] = None,
        limit: Optional[int] = None,
        include_fuzzy: bool = True,
    ) -> List[AutocompleteResult]:
        """
        Search for autocomplete suggestions.
        
        Args:
            query: The search query
            category: Optional category filter
            limit: Maximum results (default: max_results)
            include_fuzzy: Whether to include fuzzy matches
            
        Returns:
            List of autocomplete results
        """
        if limit is None:
            limit = self._max_results
        
        query_lower = query.lower().strip()
        
        if len(query_lower) < self._min_query_length:
            return []
        
        results: List[AutocompleteResult] = []
        seen: Set[str] = set()
        
        # 1. Exact prefix matches
        prefix_results = self._get_prefix_matches(query_lower, category)
        for suggestion in prefix_results[:limit]:
            if suggestion.text not in seen:
                score = self._calculate_score(suggestion, query_lower, exact_prefix=True)
                results.append(AutocompleteResult(
                    query=suggestion.text,
                    display_text=suggestion.text,
                    category=suggestion.category,
                    score=score,
                    metadata={"match_type": "prefix"},
                ))
                seen.add(suggestion.text)
        
        # 2. Fuzzy matches (if enabled and needed)
        if self._enable_fuzzy and include_fuzzy and len(results) < limit:
            fuzzy_results = self._get_fuzzy_matches(query_lower, category, seen)
            for suggestion, similarity in fuzzy_results:
                if len(results) >= limit:
                    break
                score = self._calculate_score(suggestion, query_lower, similarity=similarity)
                results.append(AutocompleteResult(
                    query=suggestion.text,
                    display_text=suggestion.text,
                    category=suggestion.category,
                    score=score,
                    metadata={"match_type": "fuzzy", "similarity": similarity},
                ))
                seen.add(suggestion.text)
        
        # 3. Related suggestions (same category)
        if category and len(results) < limit:
            related = self._get_related_suggestions(category, seen, limit - len(results))
            results.extend(related)
        
        # Sort by score
        results.sort(key=lambda r: r.score, reverse=True)
        
        return results[:limit]
    
    def _get_prefix_matches(
        self,
        query: str,
        category: Optional[str] = None,
    ) -> List[SearchSuggestion]:
        """Get suggestions that start with the query."""
        node = self._trie_root
        
        # Navigate to query node
        for char in query:
            if char not in node.children:
                return []
            node = node.children[char]
        
        # Get all suggestions from this node
        suggestions = node.suggestions
        
        # Filter by category if specified
        if category:
            suggestions = [s for s in suggestions if s.category == category]
        
        return suggestions
    
    def _get_fuzzy_matches(
        self,
        query: str,
        category: Optional[str],
        exclude: Set[str],
    ) -> List[Tuple[SearchSuggestion, float]]:
        """Get fuzzy matches for the query."""
        matches = []
        
        # Get candidate set (same category or all)
        if category:
            candidates = [
                self._suggestions[s]
                for s in self._category_index[category]
                if s not in exclude
            ]
        else:
            candidates = [s for s in self._suggestions.values() if s.text not in exclude]
        
        # Calculate similarity for each
        for suggestion in candidates:
            similarity = self._calculate_similarity(query, suggestion.text)
            if similarity >= self._fuzzy_threshold:
                matches.append((suggestion, similarity))
        
        # Sort by similarity
        matches.sort(key=lambda x: x[1], reverse=True)
        
        return matches[:self._max_results]
    
    def _calculate_similarity(self, s1: str, s2: str) -> float:
        """Calculate string similarity using Levenshtein distance."""
        # Simple implementation - could use python-Levenshtein for production
        if s1 == s2:
            return 1.0
        
        # Check if one contains the other
        if s1 in s2 or s2 in s1:
            longer = max(len(s1), len(s2))
            shorter = min(len(s1), len(s2))
            return shorter / longer
        
        # Calculate Levenshtein distance
        distance = self._levenshtein_distance(s1, s2)
        max_len = max(len(s1), len(s2))
        
        if max_len == 0:
            return 1.0
        
        return 1.0 - (distance / max_len)
    
    def _levenshtein_distance(self, s1: str, s2: str) -> int:
        """Calculate Levenshtein distance between two strings."""
        if len(s1) < len(s2):
            return self._levenshtein_distance(s2, s1)
        
        if len(s2) == 0:
            return len(s1)
        
        previous_row = range(len(s2) + 1)
        for i, c1 in enumerate(s1):
            current_row = [i + 1]
            for j, c2 in enumerate(s2):
                insertions = previous_row[j + 1] + 1
                deletions = current_row[j] + 1
                substitutions = previous_row[j] + (c1 != c2)
                current_row.append(min(insertions, deletions, substitutions))
            previous_row = current_row
        
        return previous_row[-1]
    
    def _calculate_score(
        self,
        suggestion: SearchSuggestion,
        query: str,
        exact_prefix: bool = False,
        similarity: float = 1.0,
    ) -> float:
        """Calculate relevance score for a suggestion."""
        score = 0.0
        
        # Base popularity score (0-50)
        score += min(suggestion.popularity / 100, 50)
        
        # Exact prefix bonus (0-30)
        if exact_prefix:
            if suggestion.text == query:
                score += 30  # Exact match
            elif suggestion.text.startswith(query):
                score += 20  # Prefix match
        
        # Similarity score (0-20)
        score += similarity * 20
        
        # Recency bonus (0-10)
        if suggestion.last_searched:
            days_ago = (datetime.utcnow() - suggestion.last_searched).days
            if days_ago < 7:
                score += 10 - days_ago
        
        return score
    
    def _get_related_suggestions(
        self,
        category: str,
        exclude: Set[str],
        limit: int,
    ) -> List[AutocompleteResult]:
        """Get related suggestions from the same category."""
        results = []
        
        category_suggestions = [
            self._suggestions[s]
            for s in self._category_index[category]
            if s.text not in exclude
        ]
        
        # Sort by popularity
        category_suggestions.sort(key=lambda s: s.popularity, reverse=True)
        
        for suggestion in category_suggestions[:limit]:
            results.append(AutocompleteResult(
                query=suggestion.text,
                display_text=suggestion.text,
                category=suggestion.category,
                score=suggestion.popularity / 10,
                metadata={"match_type": "related"},
            ))
        
        return results
    
    def record_search(self, query: str, category: Optional[str] = None) -> None:
        """Record a search for analytics and trending."""
        query_lower = query.lower().strip()
        
        # Update suggestion if exists
        if query_lower in self._suggestions:
            suggestion = self._suggestions[query_lower]
            suggestion.popularity += 1
            suggestion.last_searched = datetime.utcnow()
        else:
            # Add as new suggestion
            self.add_suggestion(query_lower, category, popularity=1)
        
        # Add to recent searches
        self._recent_searches.append((query_lower, datetime.utcnow()))
        
        # Clean old entries
        cutoff = datetime.utcnow() - self._trending_window
        self._recent_searches = [
            (q, t) for q, t in self._recent_searches if t > cutoff
        ]
        
        # Update trending
        self._trending[query_lower] += 1
        
        logger.debug("Recorded search", query=query_lower, category=category)
    
    def get_trending(self, limit: int = 10) -> List[AutocompleteResult]:
        """Get trending searches."""
        # Clean old trending data
        cutoff = datetime.utcnow() - self._trending_window
        self._recent_searches = [
            (q, t) for q, t in self._recent_searches if t > cutoff
        ]
        
        # Recalculate trending
        trending = defaultdict(int)
        for query, _ in self._recent_searches:
            trending[query] += 1
        
        # Get top trending
        top_trending = heapq.nlargest(limit, trending.items(), key=lambda x: x[1])
        
        results = []
        for query, count in top_trending:
            suggestion = self._suggestions.get(query)
            if suggestion:
                results.append(AutocompleteResult(
                    query=query,
                    display_text=query,
                    category=suggestion.category,
                    score=count,
                    metadata={"match_type": "trending", "search_count": count},
                ))
        
        return results
    
    def get_recent(self, limit: int = 10) -> List[AutocompleteResult]:
        """Get recent searches."""
        seen = set()
        results = []
        
        for query, timestamp in reversed(self._recent_searches):
            if query not in seen:
                suggestion = self._suggestions.get(query)
                results.append(AutocompleteResult(
                    query=query,
                    display_text=query,
                    category=suggestion.category if suggestion else None,
                    score=0,
                    metadata={"match_type": "recent", "timestamp": timestamp.isoformat()},
                ))
                seen.add(query)
                
                if len(results) >= limit:
                    break
        
        return results
    
    def clear(self) -> None:
        """Clear all suggestions and history."""
        self._trie_root = TrieNode()
        self._suggestions = {}
        self._category_index = defaultdict(set)
        self._recent_searches = []
        self._trending = defaultdict(int)
        
        logger.info("Cleared all autocomplete data")
    
    def get_stats(self) -> Dict[str, Any]:
        """Get autocomplete system statistics."""
        return {
            "total_suggestions": len(self._suggestions),
            "categories": len(self._category_index),
            "recent_searches": len(self._recent_searches),
            "trending_queries": len(self._trending),
        }


# Global instance
search_autocomplete = SearchAutocomplete()
