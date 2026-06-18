"""
Report delivery over SMTP (separate from the Resend magic-link path in
portal/email.py, which is left untouched for the Scale portal). Sends each
investor their own statement PDF as an attachment. Used only after the operator
confirms the send list.
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

from .config import settings


class EmailNotConfigured(Exception):
    """Raised when SMTP settings are missing."""


def smtp_configured() -> bool:
    return bool(settings.smtp_host and settings.smtp_from)


def send_report_email(
    *, to: str, investor_name: str, quarter: str, pdf_path: str,
    subject: str | None = None, body: str | None = None,
) -> None:
    """Send one statement with the PDF attached. A custom subject/body override the
    default template (used by the per-investor compose flow). Raises
    EmailNotConfigured / smtplib errors on failure."""
    if not smtp_configured():
        raise EmailNotConfigured("SMTP is not configured. Set SMTP_HOST and SMTP_FROM in Settings.")

    msg = EmailMessage()
    msg["Subject"] = subject or f"Your {quarter} statement — K Street Capital"
    msg["From"] = settings.smtp_from
    msg["To"] = to
    msg.set_content(body or (
        f"Dear {investor_name},\n\n"
        f"Your {quarter} performance statement from K Street Capital is attached.\n\n"
        "This report is confidential and intended solely for you.\n\n"
        "K Street Capital"
    ))
    data = Path(pdf_path).read_bytes()
    msg.add_attachment(data, maintype="application", subtype="pdf", filename=Path(pdf_path).name)

    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=30) as server:
        if settings.smtp_use_tls:
            server.starttls(context=ssl.create_default_context())
        if settings.smtp_user:
            server.login(settings.smtp_user, settings.smtp_password or "")
        server.send_message(msg)
