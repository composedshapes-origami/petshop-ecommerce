import uuid
from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class LoginCodeRequest(BaseModel):
    email: EmailStr


class LoginCodeSent(BaseModel):
    status: Literal["sent"] = "sent"
    resend_after: int
    """Seconds before another code can be requested."""
    expires_in: int
    """Seconds the code stays valid."""


class LoginVerifyRequest(BaseModel):
    email: EmailStr
    code: str = Field(pattern=r"^\d{6}$")


class MeRead(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    phone: str | None
    roles: list[str]
    is_superadmin: bool


class TokenRead(BaseModel):
    access_token: str
    token_type: Literal["bearer"] = "bearer"  # noqa: S105
    expires_in: int
    user: MeRead
