"""Models package.

Import model modules here so SQLAlchemy relationship string references
(e.g. "Category", "App") are registered before mapper configuration.
"""

from app.models.app import App
from app.models.category import Category
from app.models.install import UserInstall

__all__ = ["App", "Category", "UserInstall"]
