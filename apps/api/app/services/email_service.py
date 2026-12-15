import asyncio
import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import settings

logger = logging.getLogger("deadline_zero.email")


def is_email_configured() -> bool:
    return bool(settings.resend_api_key or (settings.smtp_host and settings.smtp_user and settings.smtp_pass))


async def send_email_notification(
    *,
    to_email: str,
    subject: str,
    html_body: str,
    text_body: str,
) -> bool:
    """Deliver email via Resend (preferred) or SMTP; returns False cleanly when unconfigured."""
    if settings.resend_api_key:
        try:
            async with httpx.AsyncClient(timeout=12.0) as client:
                resp = await client.post(
                    "https://api.resend.com/emails",
                    headers={"Authorization": f"Bearer {settings.resend_api_key}"},
                    json={
                        "from": settings.email_from,
                        "to": [to_email],
                        "subject": subject,
                        "html": html_body,
                        "text": text_body,
                    },
                )
                resp.raise_for_status()
                return True
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("Resend email delivery failed for %s: %s", to_email, exc)
            return False

    if settings.smtp_host and settings.smtp_user and settings.smtp_pass:
        def _send_smtp() -> bool:
            msg = EmailMessage()
            msg["Subject"] = subject
            msg["From"] = settings.email_from
            msg["To"] = to_email
            msg.set_content(text_body)
            msg.add_alternative(html_body, subtype="html")
            with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as server:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_pass)
                server.send_message(msg)
            return True

        try:
            return await asyncio.to_thread(_send_smtp)
        except (OSError, smtplib.SMTPException) as exc:
            logger.warning("SMTP email delivery failed for %s: %s", to_email, exc)
            return False

    return False
