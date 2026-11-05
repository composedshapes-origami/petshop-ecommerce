"""Users, roles and login state (R20, R21, D20, D21, D22)."""

import uuid
from datetime import datetime
from typing import Literal

from sqlalchemy import CheckConstraint, Column, DateTime, ForeignKey, Index, String, Uuid
from sqlmodel import Field, SQLModel

from app.models.base import IdMixin, TimestampMixin

SUPERADMIN_ROLE = "superadmin"

# D25: `none` = customer only; `active` = may use the Admin Dashboard; `suspended` = blocked.
StaffStatus = Literal["none", "active", "suspended"]

# D25: `shop` codes and sessions never open the admin; `admin` ones come from /admin/masuk.
LoginScope = Literal["shop", "admin"]


def _tz() -> DateTime:
    return DateTime(timezone=True)


class User(IdMixin, TimestampMixin, table=True):
    __tablename__ = "users"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        CheckConstraint(
            "staff_status IN ('none', 'active', 'suspended')", name="ck_users_staff_status"
        ),
    )

    email: str = Field(sa_column=Column(String(320), unique=True, nullable=False))
    """Always stored trimmed and lowercased (normalize_email)."""
    name: str | None = Field(default=None, max_length=120)
    phone: str | None = Field(default=None, max_length=32)
    is_active: bool = True
    staff_status: str = Field(default="none", max_length=16, index=True)
    """StaffStatus. Only the SUPERADMIN changes it (services/staff.py, D25)."""
    last_login_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]


class Role(IdMixin, TimestampMixin, table=True):
    __tablename__ = "roles"  # pyright: ignore[reportAssignmentType]

    name: str = Field(sa_column=Column(String(60), unique=True, nullable=False))
    description: str = Field(default="", max_length=200)
    is_system: bool = False
    """System roles (superadmin) can't be renamed, edited or deleted."""


class UserRole(SQLModel, table=True):
    __tablename__ = "user_roles"  # pyright: ignore[reportAssignmentType]

    user_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    )
    role_id: uuid.UUID = Field(
        sa_column=Column(Uuid, ForeignKey("roles.id", ondelete="CASCADE"), primary_key=True)
    )


class LoginCode(IdMixin, table=True):
    """One emailed 6-digit code. Only its HMAC is stored, never the code (D21)."""

    __tablename__ = "login_codes"  # pyright: ignore[reportAssignmentType]
    __table_args__ = (
        Index("ix_login_codes_email_created_at", "email", "created_at"),
        Index("ix_login_codes_ip_created_at", "ip", "created_at"),
    )

    email: str = Field(max_length=320)
    scope: str = Field(default="shop", max_length=8, sa_column_kwargs={"server_default": "shop"})
    code_hash: str = Field(max_length=64)
    expires_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]
    attempts: int = 0
    consumed_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    ip: str | None = Field(default=None, max_length=64)
    created_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]


class RefreshToken(IdMixin, table=True):
    """Rotating refresh token (D17). Reusing an old one revokes the whole family."""

    __tablename__ = "refresh_tokens"  # pyright: ignore[reportAssignmentType]

    user_id: uuid.UUID = Field(
        sa_column=Column(
            Uuid, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
        )
    )
    family_id: uuid.UUID = Field(index=True)
    scope: str = Field(default="shop", max_length=8, sa_column_kwargs={"server_default": "shop"})
    token_hash: str = Field(sa_column=Column(String(64), unique=True, nullable=False))
    expires_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]
    revoked_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    replaced_at: datetime | None = Field(default=None, sa_type=_tz())  # pyright: ignore[reportArgumentType]
    created_at: datetime = Field(sa_type=_tz())  # pyright: ignore[reportArgumentType]
