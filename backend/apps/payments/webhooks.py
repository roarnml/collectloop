import hashlib
import hmac
import json
import urllib.error
import urllib.request


def emit_payment_succeeded_webhook(payment):
    """
    Notify the business's configured webhook URL when a payment is verified.
    Best-effort: failures are swallowed so local reconciliation is never
    rolled back.
    """
    payment_request = payment.payment_request
    business = payment_request.business
    target_url = (business.webhook_url or "").strip()
    if not target_url:
        return False

    secret = (business.webhook_secret or "").strip()

    payload = {
        "event": "payment.succeeded",
        "reference": payment_request.reference,
        "public_id": str(payment_request.public_id),
        "transaction_id": str(payment.idempotency_key),
        "provider": payment.provider,
        "provider_reference": payment.provider_reference or "",
        "amount": str(payment.amount),
        "currency": payment.currency,
        "verified_at": payment.verified_at.isoformat() if payment.verified_at else None,
    }

    body = json.dumps(payload).encode("utf-8")
    headers = {"Content-Type": "application/json"}
    if secret:
        sig = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
        headers["X-PayTrain-Signature"] = sig

    req = urllib.request.Request(target_url, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=3):
            return True
    except (urllib.error.URLError, TimeoutError, ValueError):
        return False
