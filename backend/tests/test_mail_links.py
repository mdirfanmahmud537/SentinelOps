from app.services import mail


def test_reset_email_contains_clickable_link(monkeypatch):
    sent = {}
    monkeypatch.setattr(mail.settings, "RESEND_API_KEY", "test-key")
    monkeypatch.setattr(mail.settings, "FRONTEND_URL", "https://sentinelops-e4b.pages.dev/")
    monkeypatch.setattr(mail, "send_email", lambda to, subject, body, html_body=None: sent.update(to=to, subject=subject, body=body, html=html_body) or True)
    mail.send_token_email("a@test.com", "password reset", "tok/en+1")
    link = "https://sentinelops-e4b.pages.dev/reset-password?token=tok%2Fen%2B1"
    assert link in sent["body"]
    assert f'href="{link}"' in sent["html"]
    assert "Your token:" not in sent["body"]


def test_verify_email_contains_clickable_link(monkeypatch):
    sent = {}
    monkeypatch.setattr(mail.settings, "RESEND_API_KEY", "test-key")
    monkeypatch.setattr(mail.settings, "FRONTEND_URL", "https://sentinelops-e4b.pages.dev")
    monkeypatch.setattr(mail, "send_email", lambda to, subject, body, html_body=None: sent.update(body=body, html=html_body) or True)
    mail.send_token_email("a@test.com", "email verification", "abc")
    assert "https://sentinelops-e4b.pages.dev/verify-email?token=abc" in sent["body"]
    assert 'href="https://sentinelops-e4b.pages.dev/verify-email?token=abc"' in sent["html"]
