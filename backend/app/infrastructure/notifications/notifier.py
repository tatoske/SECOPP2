import logging
import smtplib
from email.message import EmailMessage
import httpx
from app.core.config import settings
from app.domain.ports import NotificationPort

logger = logging.getLogger(__name__)


class SmtpNotificationAdapter(NotificationPort):
    """Envía alertas por correo SMTP y/o Webhook (WhatsApp/Slack) cuando están configurados."""

    def send_alert(self, recipient: str, subject: str, body: str) -> None:
        if settings.webhook_url:
            try:
                httpx.post(
                    settings.webhook_url,
                    json={"recipient": recipient, "subject": subject, "body": body},
                    timeout=10.0,
                )
            except Exception as exc:
                logger.warning("Error enviando webhook: %s", exc)

        if not settings.smtp_host or not recipient:
            logger.info("[ALERTA SIMULADA] Para=%s | Asunto=%s | %s", recipient, subject, body)
            return

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.smtp_from
        msg["To"] = recipient
        msg.set_content(body)

        with smtplib.SMTP(settings.smtp_host, settings.smtp_port) as server:
            if settings.smtp_user and settings.smtp_pass:
                server.starttls()
                server.login(settings.smtp_user, settings.smtp_pass)
            server.send_message(msg)
