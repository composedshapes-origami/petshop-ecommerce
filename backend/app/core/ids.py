"""Primary key generation (D6).

Every table uses UUIDv7: time-ordered, so B-tree inserts stay sequential, and
generated here (not in Postgres) so the id is known before the insert.
Always use `new_id()`; never `uuid.uuid4()`.
"""

import uuid
from datetime import UTC, datetime


def new_id() -> uuid.UUID:
    return uuid.uuid7()


def id_timestamp(value: uuid.UUID) -> datetime:
    """Creation time embedded in a UUIDv7 (first 48 bits = Unix ms)."""
    if value.version != 7:
        raise ValueError(f"expected a UUIDv7, got version {value.version}")
    return datetime.fromtimestamp((value.int >> 80) / 1000, tz=UTC)
