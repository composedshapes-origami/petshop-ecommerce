import time
from datetime import UTC, datetime, timedelta

import pytest

from app.core.ids import id_timestamp, new_id


def test_new_id_is_uuid_v7() -> None:
    assert new_id().version == 7


def test_ids_sort_in_creation_order() -> None:
    ids = [new_id() for _ in range(1000)]
    assert ids == sorted(ids)
    assert len(set(ids)) == 1000


def test_ids_from_later_milliseconds_sort_after() -> None:
    first = new_id()
    time.sleep(0.002)
    assert new_id() > first


def test_id_timestamp_is_close_to_now() -> None:
    stamp = id_timestamp(new_id())
    assert abs(datetime.now(UTC) - stamp) < timedelta(seconds=2)


def test_id_timestamp_rejects_other_versions() -> None:
    import uuid

    with pytest.raises(ValueError, match="UUIDv7"):
        id_timestamp(uuid.uuid4())
