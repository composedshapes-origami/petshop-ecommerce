"""Data retention (R25, A20)."""

from datetime import datetime
from typing import Annotated, Any

from pydantic import BaseModel, ConfigDict, Field


class RetentionRead(BaseModel):
    years: int
    min_years: int
    """The shortest N allowed now: the longest product warranty, rounded up to whole years."""
    longest_warranty_months: int
    longest_warranty_product: str | None
    cutoff: datetime
    """Data older than this is removed by the next run."""
    due: dict[str, int]
    """Rows the next run would remove, per table."""
    updated_at: datetime | None
    updated_by_email: str | None
    last_run_at: datetime | None
    last_run_result: dict[str, Any] | None


class RetentionUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    years: Annotated[int, Field(ge=1, le=50)]


class RetentionRunResult(BaseModel):
    years: int
    cutoff: str
    removed: dict[str, int]
