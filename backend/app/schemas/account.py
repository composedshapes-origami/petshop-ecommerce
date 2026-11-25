"""Customer account: profile and email change (P9)."""

from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, EmailStr, StringConstraints

from app.schemas.contact import clean_text

Name = Annotated[
    str,
    StringConstraints(strip_whitespace=True, max_length=120),
    AfterValidator(clean_text),
]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^(\+62\d{8,13})?$")]
"""+62 and 8-13 digits, no spaces, like addresses (R13). Empty clears it."""
Code = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^\d{6}$")]


class ProfileIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: Name = ""
    phone: Phone = ""


class EmailChangeRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_email: EmailStr


class EmailChangeVerify(BaseModel):
    model_config = ConfigDict(extra="forbid")

    new_email: EmailStr
    code: Code
