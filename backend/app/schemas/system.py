from typing import Literal

from pydantic import BaseModel


class HealthRead(BaseModel):
    status: Literal["ok", "degraded"]
    database: Literal["up", "down"]
    timescaledb: str | None = None
    """Installed TimescaleDB extension version, or null when missing."""
    version: str
