"""Outgoing email behind a small interface (coding_style.md: integrations).

SMTP covers Mailpit in dev and any provider in prod (Brevo's SMTP relay, D11).
Tests use RecordingEmailSender.
"""

import smtplib
from dataclasses import dataclass, field
from email.message import EmailMessage
from typing import Protocol

import anyio

from app.core.config import Settings, get_settings


@dataclass(frozen=True)
class OutgoingEmail:
    to: str
    subject: str
    text: str
    html: str | None = None
    reply_to: str | None = None


class EmailSender(Protocol):
    async def send(self, message: OutgoingEmail) -> None: ...


class SmtpEmailSender:
    def __init__(self, settings: Settings) -> None:
        self._s = settings

    def _send_sync(self, message: OutgoingEmail) -> None:
        msg = EmailMessage()
        msg["From"] = self._s.mail_from
        msg["To"] = message.to
        msg["Subject"] = message.subject
        if message.reply_to:
            msg["Reply-To"] = message.reply_to
        msg.set_content(message.text)
        if message.html:
            msg.add_alternative(message.html, subtype="html")
        with smtplib.SMTP(self._s.smtp_host, self._s.smtp_port, timeout=15) as smtp:
            if self._s.smtp_starttls:
                smtp.starttls()
            if self._s.smtp_user and self._s.smtp_password:
                smtp.login(self._s.smtp_user, self._s.smtp_password)
            smtp.send_message(msg)

    async def send(self, message: OutgoingEmail) -> None:
        await anyio.to_thread.run_sync(self._send_sync, message)


@dataclass
class RecordingEmailSender:
    """Test double: keeps every message instead of sending it."""

    sent: list[OutgoingEmail] = field(default_factory=lambda: [])
    fail: bool = False

    async def send(self, message: OutgoingEmail) -> None:
        if self.fail:
            raise OSError("smtp unavailable")
        self.sent.append(message)


def get_email_sender() -> EmailSender:
    return SmtpEmailSender(get_settings())


def login_code_email(to: str, code: str, minutes: int) -> OutgoingEmail:
    text = (
        f"Kode masuk Anda: {code}\n\n"
        f"Kode ini berlaku {minutes} menit dan hanya bisa dipakai sekali.\n"
        "Jika Anda tidak meminta kode ini, abaikan email ini."
    )
    html = (
        '<div style="font-family:sans-serif;color:#0a2e4a">'
        "<p>Kode masuk Anda:</p>"
        f'<p style="font-size:32px;font-weight:700;letter-spacing:6px">{code}</p>'
        f"<p>Kode ini berlaku {minutes} menit dan hanya bisa dipakai sekali.</p>"
        '<p style="color:#4b6378">Jika Anda tidak meminta kode ini, abaikan email ini.</p>'
        "</div>"
    )
    return OutgoingEmail(to=to, subject=f"{code} adalah kode masuk Anda", text=text, html=html)


def staff_added_email(to: str, name: str, store: str, login_url: str) -> OutgoingEmail:
    """Notice only (D25): no link token, no password. They log in with a code."""
    from html import escape

    text = (
        f"Halo {name},\n\n"
        f"Anda ditambahkan sebagai staf admin {store}.\n"
        f"Masuk di {login_url} dengan email ini. Kami akan mengirim kode 6 angka.\n"
    )
    html = (
        '<div style="font-family:sans-serif;color:#0a2e4a">'
        f"<p>Halo {escape(name)},</p>"
        f"<p>Anda ditambahkan sebagai staf admin <strong>{escape(store)}</strong>.</p>"
        f'<p>Masuk di <a href="{escape(login_url)}">{escape(login_url)}</a> dengan email ini. '
        "Kami akan mengirim kode 6 angka.</p></div>"
    )
    return OutgoingEmail(to=to, subject=f"Akses admin {store}", text=text, html=html)


def email_change_code_email(to: str, code: str, minutes: int) -> OutgoingEmail:
    text = (
        f"Kode untuk mengganti email akun Anda: {code}\n\n"
        f"Kode ini berlaku {minutes} menit dan hanya bisa dipakai sekali.\n"
        "Jika Anda tidak meminta penggantian email, abaikan email ini."
    )
    html = (
        '<div style="font-family:sans-serif;color:#0a2e4a">'
        "<p>Kode untuk mengganti email akun Anda:</p>"
        f'<p style="font-size:32px;font-weight:700;letter-spacing:6px">{code}</p>'
        f"<p>Kode ini berlaku {minutes} menit dan hanya bisa dipakai sekali.</p>"
        '<p style="color:#4b6378">Jika Anda tidak meminta penggantian email, abaikan email ini.</p>'
        "</div>"
    )
    return OutgoingEmail(
        to=to, subject=f"{code} adalah kode ganti email Anda", text=text, html=html
    )


def email_changed_notice(to: str, new_email: str) -> OutgoingEmail:
    """To the OLD address, so a hijacked account can't be re-pointed in silence."""
    text = (
        f"Email akun Anda diganti menjadi {new_email}.\n\n"
        "Kalau ini bukan Anda, segera hubungi kami lewat halaman Kontak."
    )
    return OutgoingEmail(to=to, subject="Email akun Anda diganti", text=text)
