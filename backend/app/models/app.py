"""App model."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Column, String, Text, Numeric, Integer, ForeignKey, DateTime
from sqlalchemy.orm import relationship

from app.core.database import Base


class App(Base):
    """App registry."""
    __tablename__ = "apps"

    # Primary key
    id: str = Column(String(36), primary_key=True, default=lambda: str(__import__('uuid').uuid4()))

    # Basic info
    name: str = Column(String(255), nullable=False)
    slug: str = Column(String(100), nullable=False, unique=True)
    logo_url: str = Column(String(500), nullable=True)
    developer_name: str = Column(String(255), nullable=True)
    website_url: Optional[str] = Column(String(500), nullable=True)
    description: Optional[str] = Column(Text, nullable=True)

    # Features and media
    key_features = Column(Text, nullable=True)  # JSON array as string
    screenshots = Column(Text, nullable=True)   # JSON array as string

    # Metrics
    average_rating: Optional[float] = Column(Numeric(3, 1), nullable=True)
    review_count: int = Column(Integer, default=0, nullable=False)
    install_count: int = Column(Integer, default=0, nullable=False)

    # Category
    category_id: Optional[str] = Column(String(36), ForeignKey("categories.id"), nullable=True)
    category = relationship("Category", back_populates="apps")

    # Timestamps
    created_at: datetime = Column("created_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc))
    updated_at: datetime = Column("updated_at", DateTime(timezone=True), nullable=False, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    def __repr__(self) -> str:
        return f"<App(id={self.id}, name={self.name}, slug={self.slug})>"
