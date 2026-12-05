import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

log=logging.getLogger(__name__)
def send_email(to, subject, body):
    if not settings.SMTP_HOST:
        log.info("SMTP not configured; email to %s subject=%s body=%s", to, subject, body)
        return False
    try:
        msg=EmailMessage(); msg["From"]=settings.SMTP_FROM; msg["To"]=to; msg["Subject"]=subject; msg.set_content(body)
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as s:
            if settings.SMTP_USER:
                try: s.starttls()
                except smtplib.SMTPException:
                    # Server without STARTTLS: continue without TLS (login still applies).
                    log.debug("STARTTLS not supported; continuing without TLS")
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as e:
        log.warning("SMTP send failed: %s", e); return False
def send_token_email(to, kind, token):
    # Dev fallback: log token (never in API response)
    if settings.SMTP_HOST:
        send_email(to, f"SentinelOps {kind}", f"Your token: {token}")
    else:
        log.info("DEV ONLY %s token for %s: %s", kind, to, token)
