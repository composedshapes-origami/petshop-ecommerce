"""Import every table model here so Alembic's autogenerate sees it."""

from app.models.base import IdMixin, TimestampMixin

__all__ = ["IdMixin", "TimestampMixin"]
