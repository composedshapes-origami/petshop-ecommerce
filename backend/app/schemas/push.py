"""Push notifications (R27, D46): config, device subscriptions, A23 events, A24 broadcasts."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints, field_validator

_B64URL = r"^[A-Za-z0-9_-]+={0,2}$"


class PushCategory(BaseModel):
    key: str
    label: str
    default: bool


class PushConfig(BaseModel):
    """Public. `enabled` false = no VAPID keys: hide every opt-in button (D46)."""

    enabled: bool
    public_key: str | None
    broadcasts_enabled: bool
    customer_categories: list[PushCategory]


class PushKeys(BaseModel):
    p256dh: Annotated[str, StringConstraints(min_length=40, max_length=200, pattern=_B64URL)]
    auth: Annotated[str, StringConstraints(min_length=16, max_length=100, pattern=_B64URL)]


class PushSubscriptionIn(BaseModel):
    """What `PushSubscription.toJSON()` gives, plus where and what for."""

    endpoint: Annotated[str, StringConstraints(min_length=20, max_length=1000)]
    keys: PushKeys
    audience: Literal["customer", "staff"] = "customer"
    categories: list[str] | None = None
    """This audience's categories for this device. None = keep, or the defaults when new."""
    device_label: Annotated[str, StringConstraints(max_length=80, strip_whitespace=True)] = ""


class PushEndpointIn(BaseModel):
    endpoint: Annotated[str, StringConstraints(min_length=20, max_length=1000)]


class PushDeviceRead(BaseModel):
    id: uuid.UUID
    device_key: str
    """sha256(endpoint)[:24], so a page can tell which row is this browser."""
    audience: Literal["customer", "staff"]
    device_label: str
    categories: list[str]
    created_at: datetime
    last_sent_at: datetime | None
    disabled: bool


class PushStaffEvent(BaseModel):
    key: str
    label: str
    section: str
    section_label: str


class PushTestIn(BaseModel):
    endpoint: Annotated[str, StringConstraints(min_length=20, max_length=1000)] | None = None


class PushTestResult(BaseModel):
    queued: bool
    devices: int


_Title = Annotated[str, StringConstraints(min_length=3, max_length=60, strip_whitespace=True)]
_Body = Annotated[str, StringConstraints(min_length=3, max_length=160, strip_whitespace=True)]


_Image = Annotated[str, StringConstraints(max_length=500, strip_whitespace=True)]


class PushBroadcastIn(BaseModel):
    title: _Title
    body: _Body
    url: Annotated[str, StringConstraints(min_length=1, max_length=300, strip_whitespace=True)]
    """A path on our own site, such as /belanja or /blog/promo-akhir-tahun."""
    image_url: _Image | None = None
    send_at: datetime | None = None
    """None = now. A time in the future schedules it."""

    @field_validator("url")
    @classmethod
    def _own_path(cls, v: str) -> str:
        if not v.startswith("/") or v.startswith("//") or "\\" in v:
            raise ValueError("Tautan harus halaman toko sendiri, diawali /")
        return v

    @field_validator("image_url")
    @classmethod
    def _image(cls, v: str | None) -> str | None:
        if not v:
            return None
        if v.startswith("https://") or (v.startswith("/") and not v.startswith("//")):
            return v
        raise ValueError("Gambar harus https:// atau diawali /")


class PushBroadcastRead(BaseModel):
    id: uuid.UUID
    title: str
    body: str
    url: str
    image_url: str | None
    status: Literal["scheduled", "sending", "sent", "cancelled"]
    scheduled_at: datetime
    send_day: str
    created_at: datetime
    created_by_email: str | None
    sent_at: datetime | None
    recipients: int
    delivered: int
    failed: int


class PushBroadcastList(BaseModel):
    items: list[PushBroadcastRead]
    enabled: bool
    """False when push or A24 is off (open question 17): show why, offer no form."""
    audience_devices: int
    audience_customers: int


class PushAlertsResult(BaseModel):
    reminders: int = Field(ge=0)
    unprocessed: int = Field(ge=0)
    reorder: int = Field(ge=0)
    tokens: int = Field(ge=0)
    broadcasts: int = Field(ge=0)
    delivered: int = Field(ge=0)
