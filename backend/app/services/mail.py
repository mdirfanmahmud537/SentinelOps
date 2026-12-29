import html
import logging
import smtplib
from email.message import EmailMessage
from urllib.parse import quote

import httpx

from app.core.config import settings

log = logging.getLogger(__name__)


def _send_via_resend(to, subject, body, html_body=None):
    payload = {'from': settings.RESEND_FROM, 'to': [to], 'subject': subject, 'text': body}
    if html_body:
        payload['html'] = html_body
    try:
        r = httpx.post('https://api.resend.com/emails', headers={'Authorization': f'Bearer {settings.RESEND_API_KEY}'}, json=payload, timeout=10)
        if r.status_code >= 400:
            log.warning('Resend send failed: %s %s', r.status_code, r.text[:200])
            return False
        return True
    except httpx.HTTPError as e:
        log.warning('Resend send failed: %s', e)
        return False


def send_email(to, subject, body, html_body=None):
    if settings.RESEND_API_KEY:
        return _send_via_resend(to, subject, body, html_body)
    if not settings.SMTP_HOST:
        log.info('Mail not configured; email to %s subject=%s (body not logged)', to, subject)
        return False
    try:
        msg = EmailMessage()
        msg['From'] = settings.SMTP_FROM
        msg['To'] = to
        msg['Subject'] = subject
        msg.set_content(body)
        if html_body:
            msg.add_alternative(html_body, subtype='html')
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


def token_link(kind, token):
    # kind is "password reset" or "email verification" (see auth.py).
    path = 'reset-password' if 'reset' in kind else 'verify-email'
    base = settings.FRONTEND_URL.rstrip('/')
    return f"{base}/{path}?token={quote(token, safe='')}"


def send_token_email(to, kind, token):
    if settings.RESEND_API_KEY or settings.SMTP_HOST:
        link = token_link(kind, token)
        is_reset = 'reset' in kind
        action = 'Reset password' if is_reset else 'Verify email'
        expiry = 'This link expires in 1 hour.' if is_reset else 'This link expires in 7 days.'
        body = (
            f"Click the link below to {action.lower()} for your SentinelOps account:\n\n"
            f"{link}\n\n"
            f"{expiry} If you did not request this, you can ignore this email."
        )
        safe_link = html.escape(link, quote=True)
        html_body = (
            f"<p>Click the button below to {action.lower()} for your SentinelOps account:</p>"
            f'<p><a href="{safe_link}" style="display:inline-block;padding:12px 24px;'
            f'background:#059669;color:#ffffff;text-decoration:none;border-radius:8px;'
            f'font-family:sans-serif;font-weight:bold">{action}</a></p>'
            f'<p style="font-family:sans-serif;font-size:14px">Or open this link: '
            f'<a href="{safe_link}">{safe_link}</a></p>'
            f'<p style="font-family:sans-serif;font-size:14px">{expiry} '
            f"If you did not request this, you can ignore this email.</p>"
        )
        send_email(to, f'SentinelOps {kind}', body, html_body)
    elif settings.TESTING or 'localhost' in settings.FRONTEND_URL or '127.0.0.1' in settings.FRONTEND_URL:
        log.info('DEV ONLY %s token for %s: %s', kind, to, token)
    else:
        log.warning('Mail not configured in production; %s token for %s not sent', kind, to)
