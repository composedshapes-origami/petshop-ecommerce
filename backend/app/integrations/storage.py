"""Object storage behind one small interface (D18). Services depend on ObjectStorage."""

import logging
import os
from collections.abc import Callable
from pathlib import Path
from typing import Any, Protocol

import anyio
from starlette.responses import Response
from starlette.staticfiles import StaticFiles
from starlette.types import Scope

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
    """Files on disk, served by the backend at /media (D18, D43).

    Dev writes to ./var/media. Production needs a persistent disk mounted at
    MEDIA_DIR (Render Disk), or every restart loses the images."""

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
            _storage = LocalStorage(
                settings.media_dir, settings.media_public_url or settings.s3_public_url
            )
        else:
            _storage = S3Storage(settings)
    return _storage


def media_root(media_dir: str) -> str:
    """Create MEDIA_DIR and fail at startup, not on the first upload, if it can't be written."""
    root = Path(media_dir)
    try:
        root.mkdir(parents=True, exist_ok=True)
    except OSError as exc:
        raise RuntimeError(f"MEDIA_DIR {media_dir!r} can't be created: {exc}") from exc
    if not os.access(root, os.W_OK | os.X_OK):
        raise RuntimeError(
            f"MEDIA_DIR {media_dir!r} isn't writable by this user. On Render the start "
            "script hands the disk to the app user (render-start.sh)."
        )
    return str(root)


class MediaFiles(StaticFiles):
    """/media from disk. Every upload gets new keys, so a file never changes (D18)."""

    async def get_response(self, path: str, scope: Scope) -> Response:
        response = await super().get_response(path, scope)
        if response.status_code == 200:
            response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
            response.headers["Content-Disposition"] = "inline"  # D30, like S3Storage
        return response
