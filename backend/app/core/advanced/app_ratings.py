"""
App Ratings and Reviews System

Provides comprehensive app ratings and reviews with:
- Weighted rating calculation
- Review moderation
- Helpful votes
- Review analytics
- Spam detection
"""
import re
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Dict, List, Optional, Set, Tuple
from collections import defaultdict

from app.core.logging import get_logger

logger = get_logger(__name__)


class ReviewStatus(str, Enum):
    """Status of a review."""
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    FLAGGED = "flagged"


class ReviewSort(str, Enum):
    """Sorting options for reviews."""
    NEWEST = "newest"
    OLDEST = "oldest"
    HIGHEST_RATED = "highest_rated"
    LOWEST_RATED = "lowest_rated"
    MOST_HELPFUL = "most_helpful"


@dataclass
class Review:
    """An app review."""
    review_id: str
    app_id: str
    user_id: str
    user_name: str
    rating: int  # 1-5
    title: Optional[str]
    content: str
    status: ReviewStatus
    helpful_count: int = 0
    not_helpful_count: int = 0
    created_at: datetime = field(default_factory=datetime.utcnow)
    updated_at: datetime = field(default_factory=datetime.utcnow)
    verified_purchase: bool = False
    app_version: Optional[str] = None
    metadata: Dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "review_id": self.review_id,
            "app_id": self.app_id,
            "user_id": self.user_id,
            "user_name": self.user_name,
            "rating": self.rating,
            "title": self.title,
            "content": self.content,
            "status": self.status.value,
            "helpful_count": self.helpful_count,
            "not_helpful_count": self.not_helpful_count,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "verified_purchase": self.verified_purchase,
            "app_version": self.app_version,
            "helpfulness_score": self.helpfulness_score,
        }
    
    @property
    def helpfulness_score(self) -> float:
        """Calculate helpfulness score."""
        total = self.helpful_count + self.not_helpful_count
        if total == 0:
            return 0.0
        return self.helpful_count / total


@dataclass
class RatingSummary:
    """Summary of ratings for an app."""
    app_id: str
    average_rating: float
    total_reviews: int
    rating_distribution: Dict[int, int]  # rating -> count
    verified_reviews: int = 0
    
    @property
    def five_star_percentage(self) -> float:
        """Get percentage of 5-star reviews."""
        if self.total_reviews == 0:
            return 0.0
        return (self.rating_distribution.get(5, 0) / self.total_reviews) * 100
    
    def to_dict(self) -> Dict[str, Any]:
        return {
            "app_id": self.app_id,
            "average_rating": round(self.average_rating, 2),
            "total_reviews": self.total_reviews,
            "rating_distribution": self.rating_distribution,
            "verified_reviews": self.verified_reviews,
            "five_star_percentage": round(self.five_star_percentage, 2),
        }


class RatingManager:
    """
    Manages app ratings and reviews.
    
    Features:
    - Weighted rating calculation (Bayesian average)
    - Review moderation workflow
    - Helpful/unhelpful voting
    - Review analytics
    - Spam detection
    """
    
    # Bayesian average parameters
    BAYESIAN_MEAN = 3.5  # Prior mean
    BAYESIAN_MIN_REVIEWS = 10  # Minimum reviews for full weight
    
    # Spam detection patterns
    SPAM_PATTERNS = [
        r"\b(buy now|click here|visit|check out)\b.*\b(http|www|\.com|\.net|\.org)",
        r"\b(viagra|cialis|casino|lottery|prize|winner)\b",
        r"(.)\1{10,}",  # Repeated characters
        r"[A-Z]{20,}",  # All caps
    ]
    
    # Minimum content length
    MIN_CONTENT_LENGTH = 10
    MAX_CONTENT_LENGTH = 5000
    
    def __init__(self, storage_backend=None):
        self._storage = storage_backend
        self._reviews: Dict[str, Review] = {}
        self._app_reviews: Dict[str, Set[str]] = defaultdict(set)
        self._user_reviews: Dict[str, Set[str]] = defaultdict(set)
        self._pending_moderation: Set[str] = set()
        self._spam_scores: Dict[str, float] = {}
    
    def submit_review(
        self,
        app_id: str,
        user_id: str,
        user_name: str,
        rating: int,
        content: str,
        title: Optional[str] = None,
        verified_purchase: bool = False,
        app_version: Optional[str] = None,
    ) -> Tuple[Review, bool]:
        """
        Submit a new review.
        
        Returns:
            Tuple of (Review, is_spam)
        """
        # Validate rating
        if not 1 <= rating <= 5:
            raise ValueError("Rating must be between 1 and 5")
        
        # Validate content
        if len(content) < self.MIN_CONTENT_LENGTH:
            raise ValueError(f"Review content must be at least {self.MIN_CONTENT_LENGTH} characters")
        
        if len(content) > self.MAX_CONTENT_LENGTH:
            content = content[:self.MAX_CONTENT_LENGTH]
        
        # Check for spam
        is_spam, spam_score = self._detect_spam(content, user_id)
        
        # Create review
        review_id = f"{app_id}_{user_id}_{int(datetime.utcnow().timestamp())}"
        
        review = Review(
            review_id=review_id,
            app_id=app_id,
            user_id=user_id,
            user_name=user_name,
            rating=rating,
            title=title,
            content=content,
            status=ReviewStatus.FLAGGED if is_spam else ReviewStatus.PENDING,
            verified_purchase=verified_purchase,
            app_version=app_version,
            metadata={
                "spam_score": spam_score,
                "submitted_at": datetime.utcnow().isoformat(),
            },
        )
        
        # Store review
        self._reviews[review_id] = review
        self._app_reviews[app_id].add(review_id)
        self._user_reviews[user_id].add(review_id)
        self._spam_scores[review_id] = spam_score
        
        if is_spam:
            self._pending_moderation.add(review_id)
            logger.warning(
                "Potential spam review detected",
                review_id=review_id,
                spam_score=spam_score,
            )
        else:
            # Auto-approve if not spam
            review.status = ReviewStatus.APPROVED
            logger.info("Review submitted", review_id=review_id, app_id=app_id, rating=rating)
        
        return review, is_spam
    
    def _detect_spam(self, content: str, user_id: str) -> Tuple[bool, float]:
        """Detect potential spam in review content."""
        score = 0.0
        content_lower = content.lower()
        
        # Check spam patterns
        for pattern in self.SPAM_PATTERNS:
            if re.search(pattern, content, re.IGNORECASE):
                score += 0.3
        
        # Check for excessive links
        link_count = len(re.findall(r"http[s]?://|www\.", content))
        if link_count > 2:
            score += 0.2 * link_count
        
        # Check for repetitive content
        words = content_lower.split()
        unique_words = set(words)
        if len(words) > 10 and len(unique_words) / len(words) < 0.3:
            score += 0.3
        
        # Check user's review history
        user_review_count = len(self._user_reviews.get(user_id, set()))
        if user_review_count > 10:
            score += 0.1 * min(user_review_count / 10, 0.5)
        
        return score > 0.5, min(score, 1.0)
    
    def get_reviews(
        self,
        app_id: str,
        status: Optional[ReviewStatus] = None,
        sort_by: ReviewSort = ReviewSort.NEWEST,
        limit: int = 20,
        offset: int = 0,
    ) -> List[Review]:
        """Get reviews for an app."""
        review_ids = self._app_reviews.get(app_id, set())
        reviews = [self._reviews[rid] for rid in review_ids]
        
        # Filter by status
        if status:
            reviews = [r for r in reviews if r.status == status]
        else:
            # Default to approved only
            reviews = [r for r in reviews if r.status == ReviewStatus.APPROVED]
        
        # Sort
        if sort_by == ReviewSort.NEWEST:
            reviews.sort(key=lambda r: r.created_at, reverse=True)
        elif sort_by == ReviewSort.OLDEST:
            reviews.sort(key=lambda r: r.created_at)
        elif sort_by == ReviewSort.HIGHEST_RATED:
            reviews.sort(key=lambda r: r.rating, reverse=True)
        elif sort_by == ReviewSort.LOWEST_RATED:
            reviews.sort(key=lambda r: r.rating)
        elif sort_by == ReviewSort.MOST_HELPFUL:
            reviews.sort(key=lambda r: r.helpfulness_score, reverse=True)
        
        # Paginate
        return reviews[offset:offset + limit]
    
    def get_rating_summary(self, app_id: str) -> RatingSummary:
        """Get rating summary for an app."""
        review_ids = self._app_reviews.get(app_id, set())
        reviews = [
            self._reviews[rid]
            for rid in review_ids
            if self._reviews[rid].status == ReviewStatus.APPROVED
        ]
        
        if not reviews:
            return RatingSummary(
                app_id=app_id,
                average_rating=0.0,
                total_reviews=0,
                rating_distribution={i: 0 for i in range(1, 6)},
            )
        
        # Calculate distribution
        distribution = defaultdict(int)
        verified_count = 0
        
        for review in reviews:
            distribution[review.rating] += 1
            if review.verified_purchase:
                verified_count += 1
        
        # Calculate Bayesian average
        total_reviews = len(reviews)
        sum_ratings = sum(r.rating for r in reviews)
        
        # Bayesian average formula
        bayesian_numerator = (self.BAYESIAN_MEAN * self.BAYESIAN_MIN_REVIEWS) + sum_ratings
        bayesian_denominator = self.BAYESIAN_MIN_REVIEWS + total_reviews
        average = bayesian_numerator / bayesian_denominator
        
        return RatingSummary(
            app_id=app_id,
            average_rating=average,
            total_reviews=total_reviews,
            rating_distribution=dict(distribution),
            verified_reviews=verified_count,
        )
    
    def vote_helpful(self, review_id: str, user_id: str, helpful: bool) -> bool:
        """
        Vote on whether a review is helpful.
        
        Args:
            review_id: ID of the review
            user_id: ID of the voting user
            helpful: True if helpful, False if not helpful
            
        Returns:
            True if vote was recorded
        """
        review = self._reviews.get(review_id)
        if not review:
            return False
        
        # Prevent self-voting
        if review.user_id == user_id:
            return False
        
        # Record vote (in production, track per-user votes)
        if helpful:
            review.helpful_count += 1
        else:
            review.not_helpful_count += 1
        
        review.updated_at = datetime.utcnow()
        
        logger.info(
            "Review voted",
            review_id=review_id,
            user_id=user_id,
            helpful=helpful,
        )
        
        return True
    
    def moderate_review(
        self,
        review_id: str,
        new_status: ReviewStatus,
        moderator_id: str,
        reason: Optional[str] = None,
    ) -> bool:
        """Moderate a review (approve/reject/flag)."""
        review = self._reviews.get(review_id)
        if not review:
            return False
        
        old_status = review.status
        review.status = new_status
        review.updated_at = datetime.utcnow()
        review.metadata["moderated_by"] = moderator_id
        review.metadata["moderated_at"] = datetime.utcnow().isoformat()
        if reason:
            review.metadata["moderation_reason"] = reason
        
        if review_id in self._pending_moderation:
            self._pending_moderation.remove(review_id)
        
        logger.info(
            "Review moderated",
            review_id=review_id,
            old_status=old_status.value,
            new_status=new_status.value,
            moderator=moderator_id,
        )
        
        return True
    
    def get_pending_moderation(self) -> List[Review]:
        """Get reviews pending moderation."""
        return [self._reviews[rid] for rid in self._pending_moderation]
    
    def delete_review(self, review_id: str, deleted_by: str) -> bool:
        """Delete a review."""
        review = self._reviews.get(review_id)
        if not review:
            return False
        
        # Remove from indexes
        self._app_reviews[review.app_id].discard(review_id)
        self._user_reviews[review.user_id].discard(review_id)
        self._pending_moderation.discard(review_id)
        
        # Mark as deleted (soft delete)
        review.status = ReviewStatus.REJECTED
        review.metadata["deleted_by"] = deleted_by
        review.metadata["deleted_at"] = datetime.utcnow().isoformat()
        
        logger.info("Review deleted", review_id=review_id, deleted_by=deleted_by)
        
        return True
    
    def get_user_review(self, app_id: str, user_id: str) -> Optional[Review]:
        """Get a user's review for an app."""
        user_review_ids = self._user_reviews.get(user_id, set())
        
        for rid in user_review_ids:
            review = self._reviews.get(rid)
            if review and review.app_id == app_id:
                return review
        
        return None
    
    def can_review(self, app_id: str, user_id: str) -> Tuple[bool, Optional[str]]:
        """Check if a user can submit a review for an app."""
        # Check if user already reviewed
        existing = self.get_user_review(app_id, user_id)
        if existing:
            return False, "You have already reviewed this app"
        
        # Additional checks could include:
        # - Has the user used the app?
        # - Is the user banned from reviewing?
        # - Rate limiting
        
        return True, None
    
    def get_analytics(self, app_id: str) -> Dict[str, Any]:
        """Get review analytics for an app."""
        summary = self.get_rating_summary(app_id)
        reviews = self.get_reviews(app_id, limit=1000)
        
        # Calculate trends
        now = datetime.utcnow()
        recent_reviews = [r for r in reviews if (now - r.created_at).days <= 30]
        
        recent_avg = 0.0
        if recent_reviews:
            recent_avg = sum(r.rating for r in recent_reviews) / len(recent_reviews)
        
        # Sentiment indicators
        positive_words = ["great", "excellent", "amazing", "love", "perfect", "awesome"]
        negative_words = ["terrible", "awful", "hate", "worst", "bad", "useless"]
        
        positive_count = 0
        negative_count = 0
        
        for review in reviews:
            content_lower = review.content.lower()
            if any(word in content_lower for word in positive_words):
                positive_count += 1
            if any(word in content_lower for word in negative_words):
                negative_count += 1
        
        return {
            "summary": summary.to_dict(),
            "recent_average": round(recent_avg, 2),
            "recent_reviews_count": len(recent_reviews),
            "sentiment": {
                "positive_mentions": positive_count,
                "negative_mentions": negative_count,
            },
            "response_rate": 0.0,  # Placeholder for developer response rate
        }


# Global instance
rating_manager = RatingManager()
