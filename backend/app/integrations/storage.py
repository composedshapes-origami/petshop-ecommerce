"""Object storage behind one small interface (D18). Services depend on ObjectStorage."""

import logging
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

import anyio

from app.core.config import Settings, get_settings
from app.core.errors import AppError

log = logging.getLogger(__name__)


class ObjectStorage(Protocol):
    async def put(self, key: str, data: bytes, content_type: str) -> None: ...
    async def delete(self, keys: list[str]) -> None: ...
    def public_url(self, key: str) -> str: ...


class S3Storage:
    """boto3 is synchronous, so calls run in a worker thread (coding_style.md)."""

    def __init__(self, settings: Settings) -> None:
        import boto3  # local import: heavy, and tests use the in-memory store
        from botocore.config import Config

        self._bucket = settings.s3_bucket
        self._public = settings.s3_public_url.rstrip("/")
        self._client: Any = boto3.client(  # pyright: ignore[reportUnknownMemberType]
            "s3",
            endpoint_url=settings.s3_endpoint,
            aws_access_key_id=settings.s3_access_key,
            aws_secret_access_key=settings.s3_secret_key,
            region_name=settings.s3_region,
            # boto3 ≥ 1.36 adds CRC32 checksums by default; SeaweedFS and some other
            # S3-compatible stores reject them. Only send them when an API requires it.
            config=Config(
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                s3={"addressing_style": "path"},
                # Fail in seconds, not minutes, when the bucket can't be reached.
                connect_timeout=5,
                read_timeout=30,
                retries={"max_attempts": 2},
            ),
        )

    async def _run(self, fn: Callable[..., Any], **kwargs: Any) -> Any:
        from botocore.exceptions import BotoCoreError, ClientError

        try:
            return await anyio.to_thread.run_sync(lambda: fn(**kwargs))
        except (BotoCoreError, ClientError) as exc:
            log.exception("object storage request failed")
            raise AppError(
                "STORAGE_UNAVAILABLE",
                "Penyimpanan gambar tidak tersedia. Periksa pengaturan S3 atau coba lagi nanti.",
                503,
            ) from exc

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        await self._run(
            self._client.put_object,
            Bucket=self._bucket,
            Key=key,
            Body=data,
            ContentType=content_type,
            ContentDisposition="inline",  # D30: fixed type, shown inline, never sniffed
            CacheControl="public, max-age=31536000, immutable",
        )

    async def delete(self, keys: list[str]) -> None:
        if keys:
            await self._run(
                self._client.delete_objects,
                Bucket=self._bucket,
                Delete={"Objects": [{"Key": k} for k in keys], "Quiet": True},
            )

    def public_url(self, key: str) -> str:
        return f"{self._public}/{key}"


class LocalStorage:
    """Development only: files on disk, served by the backend at /media (D18).

    Production refuses STORAGE_BACKEND=local (config.py)."""

    def __init__(self, root: str, public_base: str) -> None:
        self.root = Path(root).resolve()
        self.public_base = public_base.rstrip("/")

    def _path(self, key: str) -> Path:
        p = (self.root / key).resolve()
        if not p.is_relative_to(self.root):
            raise ValueError("bad storage key")
        return p

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        def write() -> None:
            p = self._path(key)
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_bytes(data)

        await anyio.to_thread.run_sync(write)

    async def delete(self, keys: list[str]) -> None:
        def remove() -> None:
            for k in keys:
                self._path(k).unlink(missing_ok=True)

        await anyio.to_thread.run_sync(remove)

    def public_url(self, key: str) -> str:
        return f"{self.public_base}/{key}"


class MemoryStorage:
    """For tests."""

    def __init__(self, base: str = "https://img.test") -> None:
        self.base = base
        self.objects: dict[str, tuple[bytes, str]] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.objects[key] = (data, content_type)

    async def delete(self, keys: list[str]) -> None:
        for k in keys:
            self.objects.pop(k, None)

    def public_url(self, key: str) -> str:
        return f"{self.base}/{key}"


_storage: ObjectStorage | None = None


def get_storage() -> ObjectStorage:
    global _storage
    if _storage is None:
        settings = get_settings()
        if settings.storage_backend == "local":
            _storage = LocalStorage(settings.media_dir, settings.s3_public_url)
        else:
            _storage = S3Storage(settings)
    return _storage
