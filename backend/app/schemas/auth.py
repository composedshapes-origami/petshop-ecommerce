import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field

from app.models.auth import LoginScope


class LoginCodeRequest(BaseModel):
    email: EmailStr
    scope: LoginScope = "shop"
    """`admin` is sent by /admin/masuk: only active staff get a code (D25)."""


class LoginCodeSent(BaseModel):
    status: Literal["sent"] = "sent"
    resend_after: int
    """Seconds before another code can be requested."""
    expires_in: int
    """Seconds the code stays valid."""


class LoginVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")
    scope: LoginScope = "shop"


class MeRead(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    phone: str | None
    roles: list[str]
    is_superadmin: bool
    staff_status: str = "none"
    can_change_email: bool = True
    """False only for the SUPERADMIN_EMAIL account (P9, D22)."""
    admin_session: bool = False
    """True when this session came from /admin/masuk. Only then does the admin open (D25)."""
    permissions: dict[str, list[str]] = Field(default_factory=lambda: {})
    """`{ section: [actions] }` for showing/hiding admin controls. The API re-checks (D26)."""
    admin_node_ids: list[uuid.UUID] = Field(default_factory=lambda: [])
    """Admin menu nodes this user may List (usednd-menu sidebar, D19)."""


class TokenRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: MeRead


class LogoutIn(BaseModel):
    push_endpoint: str | None = Field(default=None, max_length=1000)
    """This browser's push endpoint, if it has one: its subscription is deleted (R27, D46)."""
