"""FastAPI Dependency injection package."""
from app.dependencies.db import get_database

__all__ = ["get_database"]

