import hashlib
import hmac
import os
from decimal import Decimal

import requests
from rest_framework.exceptions import ValidationError

from apps.payments.models import PaymentTransaction
from apps.payments.services import mark_transaction_failed, mark_transaction_succeeded
from .base import BasePaymentProvider, PaymentProviderError


PAYSTACK_BASE_URL = "https://api.paystack.co"
REQUEST_TIMEOUT_SECONDS = 15


def get_paystack_secret_key():
    mode = os.getenv("PAYSTACK_MODE", "TEST").strip().upper()
    if mode == "LIVE":
        key = os.getenv("PAYSTACK_LIVE_SECRET_KEY") or os.getenv("PAYSTACK_SECRET_KEY", "")
    else:
        key = os.getenv("PAYSTACK_TEST_SECRET_KEY") or os.getenv("PAYSTACK_SECRET_KEY", "")
    return key.strip()


def is_paystack_configured():
    return bool(get_paystack_secret_key())


FALLBACK_BANKS = [
    {"name": "Access Bank", "code": "044"},
    {"name": "First Bank of Nigeria", "code": "011"},
    {"name": "Guaranty Trust Bank (GTBank)", "code": "058"},
    {"name": "United Bank for Africa (UBA)", "code": "033"},
    {"name": "Zenith Bank", "code": "057"},
    {"name": "Kuda Bank", "code": "50211"},
    {"name": "OPay", "code": "999992"},
    {"name": "PalmPay", "code": "999991"},
    {"name": "Moniepoint MFB", "code": "50515"},
]


def list_paystack_banks():
    secret = get_paystack_secret_key()
    if not secret:
        return FALLBACK_BANKS
    try:
        resp = requests.get(
            f"{PAYSTACK_BASE_URL}/bank?country=nigeria",
            headers={"Authorization": f"Bearer {secret}"},
            timeout=10,
        )
        body = resp.json()
        if resp.ok and body.get("status") and isinstance(body.get("data"), list):
            return [
                {"name": b["name"], "code": b["code"]}
                for b in body["data"]
                if b.get("name") and b.get("code")
            ]
    except (requests.RequestException, ValueError):
        pass
    return FALLBACK_BANKS


def create_paystack_subaccount(business_name: str, bank_code: str, account_number: str, fee_bps: int):
    secret = get_paystack_secret_key()
    if not secret or not bank_code or not account_number:
        return None
    percentage_charge = round(fee_bps / 100.0, 2)
    try:
        resp = requests.post(
            f"{PAYSTACK_BASE_URL}/subaccount",
            json={
                "business_name": business_name,
                "settlement_bank": bank_code,
                "account_number": account_number,
                "percentage_charge": percentage_charge,
            },
            headers={
                "Authorization": f"Bearer {secret}",
                "Content-Type": "application/json",
            },
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        body = resp.json()
        if resp.ok and body.get("status") and body.get("data", {}).get("subaccount_code"):
            return body["data"]["subaccount_code"]
    except (requests.RequestException, ValueError):
        return None
    return None


def verify_paystack_signature(raw_body: bytes, signature: str) -> bool:
    secret = get_paystack_secret_key()
    if not secret or not signature:
        return False
    expected = hmac.new(
        secret.encode("utf-8"),
        raw_body,
        hashlib.sha512,
    ).hexdigest()
    return hmac.compare_digest(expected, signature)


class PaystackProvider(BasePaymentProvider):
    name = "paystack"

    def _headers(self):
        secret = get_paystack_secret_key()
        if not secret:
            raise PaymentProviderError("Paystack secret key is not configured.")
        return {
            "Authorization": f"Bearer {secret}",
            "Content-Type": "application/json",
        }

    def initiate_payment(self, payment, callback_url=None):
        payment_request = payment.payment_request
        customer = payment_request.customer

        reference = payment.provider_reference or f"PT-{payment.idempotency_key}"
        amount_minor = int((payment.amount * Decimal("100")).quantize(Decimal("1")))
        business = payment_request.business
        fee_bps = getattr(business, "platform_fee_bps", 150)
        platform_fee_minor = int((Decimal(amount_minor) * Decimal(fee_bps) / Decimal("10000")).quantize(Decimal("1")))

        email = (customer.email or "").strip() if customer else ""
        if not email:
            email = f"customer-{payment_request.customer_id}@paytrain.app"

        payload = {
            "email": email,
            "amount": amount_minor,
            "currency": payment.currency.upper(),
            "reference": reference,
            "metadata": {
                "payment_request_id": str(payment_request.public_id),
                "payment_request_reference": payment_request.reference,
                "transaction_key": str(payment.idempotency_key),
                "business_name": business.name,
                "platform_fee_minor": platform_fee_minor,
                "plan": getattr(business, "plan", "starter"),
            },
        }

        subaccount = (getattr(business, "paystack_subaccount_code", "") or "").strip()
        if subaccount:
            payload["subaccount"] = subaccount
            if platform_fee_minor > 0:
                payload["transaction_charge"] = platform_fee_minor

        effective_callback = (
            callback_url
            or (payment_request.business.callback_url or "").strip()
            or os.getenv("PAYSTACK_CALLBACK_URL", "").strip()
        )
        if effective_callback:
            payload["callback_url"] = effective_callback

        try:
            response = requests.post(
                f"{PAYSTACK_BASE_URL}/transaction/initialize",
                json=payload,
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            raise PaymentProviderError(f"Unable to reach Paystack: {exc}") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise PaymentProviderError("Invalid JSON response from Paystack.") from exc

        if response.status_code >= 500:
            raise PaymentProviderError(
                body.get("message") or "Paystack is temporarily unavailable."
            )

        if response.status_code >= 400 or not body.get("status"):
            raise ValidationError(
                body.get("message") or "Paystack rejected the payment initialization."
            )

        data = body.get("data") or {}
        checkout_url = data.get("authorization_url") or ""
        provider_ref = data.get("reference") or reference

        if not checkout_url:
            raise PaymentProviderError("Paystack did not return a checkout URL.")

        PaymentTransaction.objects.filter(pk=payment.pk).update(
            provider=self.name,
            provider_reference=provider_ref,
            checkout_url=checkout_url,
            provider_status="initialized",
        )
        payment.provider = self.name
        payment.provider_reference = provider_ref
        payment.checkout_url = checkout_url
        payment.provider_status = "initialized"

        return {
            "checkout_url": checkout_url,
            "provider_reference": provider_ref,
            "next_step": "redirect_to_checkout",
        }

    def verify_payment(self, payment):
        reference = payment.provider_reference or f"PT-{payment.idempotency_key}"

        try:
            response = requests.get(
                f"{PAYSTACK_BASE_URL}/transaction/verify/{reference}",
                headers=self._headers(),
                timeout=REQUEST_TIMEOUT_SECONDS,
            )
        except requests.RequestException as exc:
            raise PaymentProviderError(f"Unable to verify with Paystack: {exc}") from exc

        try:
            body = response.json()
        except ValueError as exc:
            raise PaymentProviderError("Invalid JSON response from Paystack.") from exc

        if response.status_code >= 500:
            raise PaymentProviderError(
                body.get("message") or "Paystack verification is temporarily unavailable."
            )

        if response.status_code >= 400 or not body.get("status"):
            # Paystack returns 400/404 if the customer hasn't opened checkout yet.
            return {
                "status": "pending",
                "message": body.get("message") or "Waiting for payment completion.",
            }

        data = body.get("data") or {}
        tx_status = str(data.get("status") or "").lower()

        if tx_status == "success":
            amount_minor = data.get("amount")
            currency = str(data.get("currency") or payment.currency).upper()
            if amount_minor is None:
                raise PaymentProviderError("Paystack verification response missing amount.")

            verified_amount = (Decimal(str(amount_minor)) / Decimal("100")).quantize(Decimal("0.01"))
            sanitized = {
                "id": data.get("id"),
                "reference": data.get("reference"),
                "status": tx_status,
                "channel": data.get("channel"),
                "paid_at": data.get("paid_at"),
                "currency": currency,
                "amount_minor": amount_minor,
                "fees": data.get("fees"),
            }
            mark_transaction_succeeded(
                transaction_id=payment.id,
                provider_reference=data.get("reference") or reference,
                verified_amount=verified_amount,
                verified_currency=currency,
                provider_status=tx_status,
                sanitized_payload=sanitized,
            )
            return {
                "status": "succeeded",
                "message": "Payment verified with Paystack.",
            }

        if tx_status in ("failed", "reversed", "abandoned"):
            reason = data.get("gateway_response") or f"Paystack reported status: {tx_status}"
            mark_transaction_failed(
                transaction_id=payment.id,
                reason=reason,
                provider_status=tx_status,
            )
            return {
                "status": "failed",
                "message": reason,
            }

        return {
            "status": "pending",
            "message": f"Payment is currently {tx_status or 'pending'} with Paystack.",
        }
