"""Store branding: draft → publish, history, restore, reset (A17, D31).

Admin writes only flush; the request's AuditDep commits them with the log row (D27).

Invariants (enforced by partial unique indexes too):
- exactly one `published` version; it's created from the defaults if missing,
- at most one `draft`; saving replaces its data, restore/reset overwrite it.
"""

import uuid
from datetime import UTC, datetime

from sqlalchemy import text
from sqlalchemy.dialects.postgresql import insert
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.core.ids import new_id
from app.integrations.storage import ObjectStorage
from app.models.auth import User
from app.models.brand import BrandVersion
from app.models.content import Media
from app.schemas.brand import BrandData, BrandVersionRead
from app.schemas.content import MediaRead
from app.services.contrast import check_contrast
from app.services.media import media_read, require_media


def utcnow() -> datetime:
    return datetime.now(UTC)


async def get_published(session: AsyncSession) -> BrandVersion:
    """The live brand. Self-heals from the defaults if the seed row is missing."""
    row = (
        await session.exec(select(BrandVersion).where(col(BrandVersion.status) == "published"))
    ).first()
    if row is not None:
        return row
    await session.exec(  # pyright: ignore[reportCallIssue, reportArgumentType]
        insert(BrandVersion)
        .values(
            id=new_id(),
            status="published",
            data=BrandData().model_dump(mode="json"),
            published_at=utcnow(),
        )
        .on_conflict_do_nothing(
            # A literal predicate: Postgres can't match a partial index to a bound parameter.
            index_elements=["status"],
            index_where=text("status = 'published'"),
        )
    )
    await session.commit()
    row = (
        await session.exec(select(BrandVersion).where(col(BrandVersion.status) == "published"))
    ).one()
    return row


async def get_draft(session: AsyncSession, *, lock: bool = False) -> BrandVersion | None:
    stmt = select(BrandVersion).where(col(BrandVersion.status) == "draft")
    if lock:
        stmt = stmt.with_for_update()
    return (await session.exec(stmt)).first()


async def save_draft(session: AsyncSession, data: BrandData, user: User) -> BrandVersion:
    await require_media(session, [i for i in (data.logo, data.logo_inverse) if i], "brand")
    stored = data.model_dump(mode="json")  # JSONB can't hold UUID objects
    draft = await get_draft(session, lock=True)
    if draft is None:
        draft = BrandVersion(status="draft", data=stored, created_by=user.id)
        session.add(draft)
    else:
        draft.data = stored
        draft.created_by = user.id
        draft.updated_at = utcnow()
    await session.flush()
    await session.refresh(draft)
    return draft


async def discard_draft(session: AsyncSession) -> None:
    draft = await get_draft(session, lock=True)
    if draft is not None:
        await session.delete(draft)
        await session.flush()


async def publish(session: AsyncSession, user: User) -> BrandVersion:
    draft = await get_draft(session, lock=True)
    if draft is None:
        raise AppError("NO_DRAFT", "Tidak ada draf untuk diterbitkan.", 409)
    data = BrandData.model_validate(draft.data)
    failing = [c for c in check_contrast(data.colors) if not c.passes]
    if failing:
        raise AppError(
            "BRAND_CONTRAST",
            "Beberapa warna tidak cukup kontras untuk dibaca.",
            422,
            {"failing": [c.model_dump() for c in failing]},
        )
    current = (
        await session.exec(
            select(BrandVersion).where(col(BrandVersion.status) == "published").with_for_update()
        )
    ).first()
    now = utcnow()
    if current is not None:
        current.status = "archived"
        current.updated_at = now
        await session.flush()  # free the one-published index before the draft takes it
    draft.status = "published"
    draft.published_by = user.id
    draft.published_at = now
    draft.updated_at = now
    await session.flush()
    await session.refresh(draft)
    return draft


async def history(session: AsyncSession, limit: int = 50) -> list[BrandVersion]:
    stmt = (
        select(BrandVersion)
        .where(col(BrandVersion.status).in_(["published", "archived"]))
        .order_by(col(BrandVersion.published_at).desc())
        .limit(limit)
    )
    return list((await session.exec(stmt)).all())


async def restore(session: AsyncSession, version_id: uuid.UUID, user: User) -> BrandVersion:
    source = await session.get(BrandVersion, version_id)
    if source is None or source.status == "draft":
        raise AppError("NOT_FOUND", "Versi tidak ditemukan.", 404)
    return await save_draft(session, BrandData.model_validate(source.data), user)


async def reset_to_defaults(session: AsyncSession, user: User) -> BrandVersion:
    return await save_draft(session, BrandData(), user)


async def logos(
    session: AsyncSession, storage: ObjectStorage, data: BrandData
) -> tuple[MediaRead | None, MediaRead | None]:
    """The logo and footer logo with their URLs, so clients never build S3 URLs."""
    ids = [i for i in (data.logo, data.logo_inverse) if i]
    if not ids:
        return None, None
    rows = (await session.exec(select(Media).where(col(Media.id).in_(ids)))).all()
    found = {m.id: media_read(m, storage) for m in rows}
    return (
        found.get(data.logo) if data.logo else None,
        found.get(data.logo_inverse) if data.logo_inverse else None,
    )


async def to_read(
    session: AsyncSession, storage: ObjectStorage, version: BrandVersion
) -> BrandVersionRead:
    data = BrandData.model_validate(version.data)
    emails = await _emails(session, {version.created_by, version.published_by})
    logo, logo_inverse = await logos(session, storage, data)
    return BrandVersionRead(
        id=version.id,
        status=version.status,  # pyright: ignore[reportArgumentType]
        data=data,
        logo=logo,
        logo_inverse=logo_inverse,
        contrast=check_contrast(data.colors),
        created_at=version.created_at,
        created_by_email=emails.get(version.created_by),
        published_at=version.published_at,
        published_by_email=emails.get(version.published_by),
    )


async def _emails(session: AsyncSession, ids: set[uuid.UUID | None]) -> dict[uuid.UUID | None, str]:
    wanted = [i for i in ids if i is not None]
    if not wanted:
        return {}
    rows = await session.exec(select(User.id, User.email).where(col(User.id).in_(wanted)))
    return {uid: email for uid, email in rows.all()}
