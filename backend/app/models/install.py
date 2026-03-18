"""Install model - User app installations."""
from datetime import datetime, timezone

from sqlalchemy import Column, String, DateTime, Index
from sqlalchemy.orm import declared_attr

from app.core.database import Base


class UserInstall(Base):
    """User app installation tracking."""
    __tablename__ = "user_installs"

    # Primary key
    id: str = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Foreign keys (user and app identifiers)
    user_id: str = Column(String(255), nullable=False, index=True, comment="User ID (from auth)")
    app_slug: str = Column(String(100), nullable=False, index=True, comment="App slug")

    # Installation tracking
    installed_at: datetime = Column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(timezone.utc),
        comment="When the app was installed"
    )

    # Composite index for fast lookups
    __table_args__ = (
        Index('ix_user_installs_user_app', 'user_id', 'app_slug', unique=True),
        Index('ix_user_installs_installed_at', 'installed_at'),
    )

    def __repr__(self) -> str:
        return f"<UserInstall(id={self.id}, user_id={self.user_id}, app_slug={self.app_slug})>"
