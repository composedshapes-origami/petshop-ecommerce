"""Menus, roles, permissions, staff, activity log (A13-A16, D25-D27)."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal, Self

from pydantic import BaseModel, ConfigDict, EmailStr, Field, StringConstraints, model_validator

from app.models.rbac import MenuKey, PermissionCode
from app.schemas.common import SafeUrl

IconKey = Annotated[str, StringConstraints(pattern=r"^[a-z0-9-]{1,40}$")]
MenuText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]

MAX_DEPTH = 2  # header, footer and admin menus are two levels (A13)
MAX_NODES = 200


class MenuNodeIn(BaseModel):
    """usednd-menu's MenuNode. `children` present (even empty) ⇒ parent."""

    model_config = ConfigDict(extra="forbid")

    id: uuid.UUID
    text: MenuText
    url: SafeUrl | None = None
    icon: IconKey | None = None
    children: list[MenuNodeIn] | None = None


class MenuNodeOut(BaseModel):
    id: uuid.UUID
    text: str
    url: str | None = None
    icon: str | None = None
    children: list[MenuNodeOut] | None = None
    permission_key: str | None = None


class MenuUpdate(BaseModel):
    nodes: list[MenuNodeIn] = Field(max_length=MAX_NODES)


class MenuRead(BaseModel):
    menu_key: MenuKey
    nodes: list[MenuNodeOut]


class PermissionRead(BaseModel):
    code: PermissionCode
    label: str
    position: int


RoleName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]


class RoleCreate(BaseModel):
    name: RoleName
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""


class RoleUpdate(BaseModel):
    name: RoleName | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = (
        None
    )


class RoleRead(BaseModel):
    id: uuid.UUID
    name: str
    description: str
    is_system: bool
    user_count: int
    created_at: datetime


# Module-level alias: inside RoleGrants a field is literally called `list`.
NodeIds = list[uuid.UUID]


class RoleGrants(BaseModel):
    """`{ action: terminal admin-menu node ids }`, the usednd-menu table's output (D26)."""

    model_config = ConfigDict(extra="forbid")

    list: NodeIds = Field(default_factory=lambda: [])
    view: NodeIds = Field(default_factory=lambda: [])
    create: NodeIds = Field(default_factory=lambda: [])
    update: NodeIds = Field(default_factory=lambda: [])
    delete: NodeIds = Field(default_factory=lambda: [])
    export: NodeIds = Field(default_factory=lambda: [])


StaffStatusIn = Literal["active", "suspended"]


class StaffCreate(BaseModel):
    email: EmailStr
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
    role_ids: list[uuid.UUID] = Field(min_length=1)


class StaffUpdate(BaseModel):
    name: (
        Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=120)]
        | None
    ) = None
    role_ids: list[uuid.UUID] | None = Field(default=None, min_length=1)
    staff_status: StaffStatusIn | None = None

    @model_validator(mode="after")
    def _something(self) -> Self:
        if self.name is None and self.role_ids is None and self.staff_status is None:
            raise ValueError("nothing to change")
        return self


class StaffRoleRead(BaseModel):
    id: uuid.UUID
    name: str


class StaffRead(BaseModel):
    id: uuid.UUID
    email: str
    name: str | None
    staff_status: str
    roles: list[StaffRoleRead]
    last_login_at: datetime | None
    created_at: datetime


class ActivityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    created_at: datetime
    user_id: uuid.UUID | None
    user_email: str | None
    role_names: list[str]
    ip: str | None
    user_agent: str | None
    menu_key: str | None
    action: str
    granted: bool
    entity: str | None
    entity_id: str | None
    method: str | None
    path: str | None
    status_code: int | None
    before: dict[str, Any] | None
    after: dict[str, Any] | None
    details: dict[str, Any] | None
