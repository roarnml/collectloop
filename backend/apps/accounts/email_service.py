import json
import os
import urllib.error
import urllib.request

from django.conf import settings
from django.core.mail import send_mail


def send_paytrain_email(to_email: str, subject: str, text_body: str, html_body: str | None = None) -> bool:
    """
    Send transactional auth/notification email via Resend (when RESEND_API_KEY
    is set) or Django's configured EMAIL_BACKEND (SMTP or console).
    """
    to_email = (to_email or "").strip()
    if not to_email:
        return False

    resend_key = os.getenv("RESEND_API_KEY", "").strip()
    from_email = os.getenv("EMAIL_FROM", "").strip() or getattr(
        settings, "DEFAULT_FROM_EMAIL", "PayTrain <no-reply@paytrain.app>"
    )

    if resend_key:
        payload = {
            "from": from_email,
            "to": [to_email],
            "subject": subject,
            "text": text_body,
        }
        if html_body:
            payload["html"] = html_body
        req = urllib.request.Request(
            "https://api.resend.com/emails",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "Authorization": f"Bearer {resend_key}",
                "Content-Type": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=10):
                return True
        except (urllib.error.URLError, TimeoutError, ValueError):
            return False

    try:
        send_mail(
            subject=subject,
            message=text_body,
            from_email=from_email,
            recipient_list=[to_email],
            html_message=html_body,
            fail_silently=False,
        )
        return True
    except Exception:
        return False
