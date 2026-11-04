"""Menus, permissions and role grants (A13, A14, D19, D26)."""

import uuid
from typing import Literal

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, String, Uuid
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, TimestampMixin

MenuKey = Literal["header", "footer", "admin"]
PermissionCode = Literal["list", "view", "create", "update", "delete", "export"]
PERMISSION_CODES: tuple[PermissionCode, ...] = (
    "list",
    "view",
    "create",
    "update",
    "delete",
    "export",
)


class MenuNode(IdMixin, TimestampMixin, table=True):
    """One item of a usednd-menu tree. `id` comes from the browser (UUIDv7, D6, D19)."""

    __tablename__ = "menu_nodes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint("menu_key IN ('header', 'footer', 'admin')", name="ck_menu_nodes_menu_key"),
        Index("ix_menu_nodes_menu_key_parent_id_position", "menu_key", "parent_id", "position"),
        Index("ix_menu_nodes_permission_key", "permission_key"),
    )

    menu_key: str = Field(max_length=16)
    parent_id: uuid.UUID | None = Field(
        default=None,
        sa_column=Column(Uuid, ForeignKey("menu_nodes.id", ondelete="CASCADE"), nullable=True),
    )
    position: int = 0
    text: str = Field(max_length=60)
    url: str | None = Field(default=None, max_length=300)
    icon: str | None = Field(default=None, max_length=40)
    is_parent: bool = False
    """usednd-menu: `children` present (even empty) ⇒ parent."""
    permission_key: str | None = Field(default=None, max_length=40)
    """Admin menu only: the section this node guards (`/admin/orders` → `orders`)."""


class Permission(SQLModel, table=True):
    """The six actions (D26). Seeded by migration, read-only in the UI."""

    __tablename__ = "permissions"  # pyright: ignore[reportAssignmentType]

    code: str = Field(primary_key=True, max_length=16)
    label: str = Field(max_length=40)
    position: int = 0


class RolePermission(SQLModel, table=True):
    """Role x admin menu node x action. Only terminal nodes are stored (D26)."""

    __tablename__ = "role_permissions"  # pyright: ignore[reportAssignmentType]

    role_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    )
    menu_node_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("menu_nodes.id", ondelete="CASCADE"), primary_key=True, index=True
        )
    )
    permission_code: str = Field(
        sa_column=Column(
            String(16), ForeignKey("permissions.code", ondelete="CASCADE"), primary_key=True
        )
    )
