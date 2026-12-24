"""Email sending. 'console' backend logs the message (development only); 'smtp' is for production."""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import get_settings

log = logging.getLogger("ewunet.mail")
outbox: list[dict] = []  # inspected by tests; harmless in production (cleared by size)


def send_email(to: str, subject: str, text: str) -> None:
    s = get_settings()
    if s.mail_backend == "smtp":
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = s.mail_from, to, subject
        msg.set_content(text)
        with smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=15) as smtp:
            smtp.starttls()
            smtp.login(s.smtp_user, s.smtp_password)
            smtp.send_message(msg)
        return
    if s.env == "production":
        raise RuntimeError("console mail backend is not allowed in production")
    outbox.append({"to": to, "subject": subject, "text": text})
    if len(outbox) > 100:
        del outbox[:50]
    # Development only (production raises above): print the body so verify/reset links can be tested locally.
    log.warning("DEV EMAIL to=%s subject=%s\n%s", to, subject, text)
