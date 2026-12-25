import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

log=logging.getLogger(__name__)
def send_email(to, subject, body):
    if not settings.SMTP_HOST:
        log.info("SMTP not configured; email to %s subject=%s (body not logged)", to, subject)
        return False
    try:
        msg=EmailMessage(); msg["From"]=settings.SMTP_FROM; msg["To"]=to; msg["Subject"]=subject; msg.set_content(body)
        # Port 465 is implicit TLS; STARTTLS on it (or plaintext login) fails.
        if settings.SMTP_PORT == 465:
            smtp = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        else:
            smtp = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        with smtp as s:
            if settings.SMTP_USER:
                # Never send credentials over a plaintext connection.
                if settings.SMTP_PORT != 465:
                    s.starttls()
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
        if settings.TESTING or "localhost" in settings.FRONTEND_URL or "127.0.0.1" in settings.FRONTEND_URL:
            log.info("DEV ONLY %s token for %s: %s", kind, to, token)
        else:
            log.warning("SMTP not configured; %s token for %s not delivered (not logged outside dev)", kind, to)
