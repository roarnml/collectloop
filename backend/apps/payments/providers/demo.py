from apps.payments.models import PaymentTransaction
from apps.payments.services import mark_transaction_failed, mark_transaction_succeeded
from .base import BasePaymentProvider


class DemoProvider(BasePaymentProvider):
    """
    Safe sandbox provider for interactive product demos when live provider
    keys are not configured or when demo mode is explicitly requested.
    """

    name = "demo"

    def initiate_payment(self, payment, callback_url=None):
        provider_ref = payment.provider_reference or f"DEMO-{payment.idempotency_key}"
        PaymentTransaction.objects.filter(pk=payment.pk).update(
            provider=self.name,
            provider_reference=provider_ref,
            provider_status="demo_pending",
        )
        payment.provider = self.name
        payment.provider_reference = provider_ref
        payment.provider_status = "demo_pending"

        return {
            "checkout_url": "",
            "provider_reference": provider_ref,
            "next_step": "demo_authorization",
        }

    def verify_payment(self, payment):
        if payment.status == PaymentTransaction.Status.SUCCEEDED:
            return {"status": "succeeded", "message": "Demo payment confirmed."}

        if payment.status == PaymentTransaction.Status.FAILED:
            return {
                "status": "failed",
                "message": payment.failure_reason or "Demo payment failed.",
            }

        return {
            "status": "pending",
            "message": "Awaiting demo payment confirmation.",
        }

    def complete_demo_payment(self, payment, outcome="succeeded"):
        if outcome == "failed":
            mark_transaction_failed(
                transaction_id=payment.id,
                reason="Simulated payment declined in demo mode.",
                provider_status="demo_failed",
            )
            return {
                "status": "failed",
                "message": "Simulated payment declined in demo mode.",
            }

        mark_transaction_succeeded(
            transaction_id=payment.id,
            provider_reference=payment.provider_reference or f"DEMO-{payment.idempotency_key}",
            verified_amount=payment.amount,
            verified_currency=payment.currency,
            provider_status="demo_confirmed",
            sanitized_payload={"mode": "demo", "simulated": True},
        )
        return {
            "status": "succeeded",
            "message": "Demo payment confirmed (simulated).",
        }
