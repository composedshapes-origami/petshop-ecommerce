"""Contact form (P12): store the message, then email it to the store."""

import logging
from datetime import timedelta

from sqlalchemy import func
from sqlmodel import col, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.errors import AppError
from app.core.security import normalize_email
from app.integrations.email import EmailSender, OutgoingEmail
from app.models.base import utcnow
from app.models.contact import ContactMessage
from app.schemas.contact import ContactIn
from app.services import content as content_service
from app.services import push

log = logging.getLogger(__name__)

PER_IP_PER_HOUR = 5
PER_EMAIL_PER_HOUR = 3


def _limited() -> AppError:
    return AppError(
        "RATE_LIMITED",
        "Terlalu banyak pesan. Coba lagi nanti atau hubungi kami lewat WhatsApp.",
        429,
        {"retry_after": 3600},
    )


async def submit(
    session: AsyncSession, sender: EmailSender, body: ContactIn, ip: str | None
) -> None:
    if body.website:
        return  # honeypot: look like a success, store and send nothing

    settings = (
        await content_service.settings_read(
            session, await content_service.get_settings_row(session)
        )
    ).data
    if not settings.contact_email:
        raise AppError(
            "CONTACT_UNAVAILABLE",
            "Formulir belum tersedia. Silakan hubungi kami lewat WhatsApp.",
            503,
        )

    email = normalize_email(str(body.email))
    hour_ago = utcnow() - timedelta(hours=1)
    per_email = (
        await session.exec(
            select(func.count())
            .select_from(ContactMessage)
            .where(ContactMessage.email == email, col(ContactMessage.created_at) > hour_ago)
        )
    ).one()
    if per_email >= PER_EMAIL_PER_HOUR:
        raise _limited()
    if ip:
        per_ip = (
            await session.exec(
                select(func.count())
                .select_from(ContactMessage)
                .where(ContactMessage.ip == ip, col(ContactMessage.created_at) > hour_ago)
            )
        ).one()
        if per_ip >= PER_IP_PER_HOUR:
            raise _limited()

    row = ContactMessage(
        name=body.name, email=email, phone=body.phone.strip(), message=body.message, ip=ip
    )
    session.add(row)
    await push.contact_message(session)
    await session.commit()

    text = (
        f"Pesan baru dari formulir kontak\n\nNama: {body.name}\nEmail: {email}\n"
        f"Telepon: {body.phone.strip() or '-'}\n\n{body.message}\n"
    )
    try:
        await sender.send(
            OutgoingEmail(
                to=settings.contact_email,
                subject="Pesan baru dari formulir kontak",
                text=text,
                reply_to=email,
            )
        )
    except Exception:
        log.exception("contact form email failed (message %s is stored)", row.id)
        raise AppError(
            "CONTACT_SEND_FAILED",
            "Pesan belum terkirim. Silakan hubungi kami lewat WhatsApp.",
            502,
        ) from None
    row.emailed = True
    await session.commit()
