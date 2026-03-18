"""Category model."""
from typing import Optional

from sqlalchemy import Column, String, Text
from sqlalchemy.orm import relationship

from app.core.database import Base


class Category(Base):
    """App category."""
    __tablename__ = "categories"

    # Primary key
    id: str = Column(String(36), primary_key=True, default=lambda: str(__import__('uuid').uuid4()))

    # Basic info
    name: str = Column(String(255), nullable=False)
    slug: str = Column(String(100), nullable=False, unique=True)
    icon_url: Optional[str] = Column(String(500), nullable=True)
    description: Optional[str] = Column(Text, nullable=True)

    # Relationship to apps
    apps = relationship("App", back_populates="category")

    def __repr__(self) -> str:
        return f"<Category(id={self.id}, name={self.name}, slug={self.slug})>"
