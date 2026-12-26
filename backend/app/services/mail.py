import logging
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)


def _send_via_resend(to, subject, body):
    try:
        r = httpx.post('https://api.resend.com/emails', headers={'Authorization': f'Bearer {settings.RESEND_API_KEY}'}, json={'from': settings.RESEND_FROM, 'to': [to], 'subject': subject, 'text': body}, timeout=10)
        if r.status_code >= 400:
            log.warning('Resend send failed: %s %s', r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError as e:
        log.warning('Resend send failed: %s', e)
        return False


def send_email(to, subject, body):
    if settings.RESEND_API_KEY:
        return _send_via_resend(to, subject, body)
    if not settings.SMTP_HOST:
        log.info('Mail not configured; email to %s subject=%s (body not logged)', to, subject)
        return False
    try:
        msg = EmailMessage()
        msg['From'] = settings.SMTP_FROM
        msg['To'] = to
        msg['Subject'] = subject
        msg.set_content(body)
        if settings.SMTP_PORT == 465:
            smtp = smtplib.SMTP_SSL(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        else:
            smtp = smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10)
        with smtp as s:
            if settings.SMTP_USER:
                if settings.SMTP_PORT != 465:
                    s.starttls()
                s.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
            s.send_message(msg)
        return True
    except (smtplib.SMTPException, OSError) as e:
        log.warning('SMTP send failed: %s', e)
        return False


def send_token_email(to, kind, token):
    if settings.RESEND_API_KEY or settings.SMTP_HOST:
        send_email(to, f'SentinelOps {kind}', f'Your token: {token}')
    elif settings.TESTING or 'localhost' in settings.FRONTEND_URL or '127.0.0.1' in settings.FRONTEND_URL:
        log.info('DEV ONLY %s token for %s: %s', kind, to, token)
    else:
        log.warning('Mail not configured in production; %s token for %s not sent', kind, to)
