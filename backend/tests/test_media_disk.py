"""D43: images on a persistent disk (Render Disk / compose `media` volume)."""

import os
from pathlib import Path

import httpx
import pytest
from fastapi import FastAPI
from pydantic import ValidationError

from app.integrations.storage import LocalStorage, MediaFiles, media_root
from tests.test_security import prod

DISK = "/var/data/media"
PUBLIC = "https://petshop-backend.onrender.com/media"


def test_production_accepts_local_storage_on_a_disk() -> None:
    s = prod(storage_backend="local", media_dir=DISK, media_public_url=PUBLIC)
    assert s.storage_backend == "local"


@pytest.mark.parametrize(
    ("media_dir", "public_url", "message"),
    [
        ("var/media", PUBLIC, "MEDIA_DIR"),
        (DISK, None, "MEDIA_PUBLIC_URL"),
        (DISK, "http://petshop-backend.onrender.com/media", "MEDIA_PUBLIC_URL"),
        (DISK, "https://localhost/media", "MEDIA_PUBLIC_URL"),
    ],
)
def test_production_refuses_a_bad_disk_setup(
    media_dir: str, public_url: str | None, message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        prod(storage_backend="local", media_dir=media_dir, media_public_url=public_url)


def test_s3_in_production_ignores_media_settings() -> None:
    assert prod(storage_backend="s3", media_dir="var/media").storage_backend == "s3"


def test_media_root_creates_the_folder(tmp_path: Path) -> None:
    target = tmp_path / "disk" / "media"
    assert media_root(str(target)) == str(target)
    assert target.is_dir()


@pytest.mark.skipif(os.geteuid() == 0, reason="root can write anywhere")
def test_media_root_fails_loudly_when_not_writable(tmp_path: Path) -> None:
    locked = tmp_path / "locked"
    locked.mkdir()
    locked.chmod(0o500)
    try:
        with pytest.raises(RuntimeError, match="isn't writable"):
            media_root(str(locked))
    finally:
        locked.chmod(0o700)


async def test_uploaded_file_is_served_with_long_cache(tmp_path: Path) -> None:
    storage = LocalStorage(str(tmp_path), PUBLIC)
    await storage.put("products/abc/800.webp", b"RIFF....WEBP", "image/webp")
    assert storage.public_url("products/abc/800.webp") == f"{PUBLIC}/products/abc/800.webp"

    app = FastAPI()
    app.mount("/media", MediaFiles(directory=str(tmp_path)), name="media")
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        ok = await client.get("/media/products/abc/800.webp")
        missing = await client.get("/media/products/nope.webp")
        escape = await client.get("/media/../../etc/passwd")

    assert ok.status_code == 200
    assert ok.content == b"RIFF....WEBP"
    assert ok.headers["content-type"] == "image/webp"
    assert ok.headers["cache-control"] == "public, max-age=31536000, immutable"
    assert ok.headers["content-disposition"] == "inline"
    assert missing.status_code == 404
    assert "cache-control" not in missing.headers
    assert escape.status_code == 404


async def test_delete_removes_the_file(tmp_path: Path) -> None:
    storage = LocalStorage(str(tmp_path), PUBLIC)
    await storage.put("brand/x/400.webp", b"x", "image/webp")
    await storage.delete(["brand/x/400.webp"])
    assert not (tmp_path / "brand/x/400.webp").exists()
