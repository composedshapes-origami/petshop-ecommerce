"""Contact form (P12)."""

import re
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints

_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def clean_text(v: str) -> str:
    return _CONTROL.sub("", v).strip()


Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=2, max_length=100),
    AfterValidator(clean_text),
]
Message = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=10, max_length=2000),
    AfterValidator(clean_text),
]
Phone = Annotated[str, StringConstraints(pattern=r"^(\+?\d[\d ]{7,17})?$")]


class ContactIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name
    email: EmailStr
    phone: Phone = ""
    message: Message
    website: Annotated[str, StringConstraints(max_length=200)] = ""
    """Honeypot: hidden from people. A bot that fills it gets a fake success."""
