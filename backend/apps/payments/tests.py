import hashlib
import hmac
import json
import os
import uuid
from datetime import timedelta
from decimal import Decimal
from unittest.mock import MagicMock, patch

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from rest_framework.test import APIClient

from apps.businesses.models import Business
from apps.customers.models import Customer
from apps.payment_requests.models import PaymentRequest
from apps.payments.models import PaymentTransaction
from apps.payments.providers.base import PaymentProviderError
from apps.payments.providers.paystack import PaystackProvider
from apps.payments.services import PROVISION_GRACE, PROVISIONING_FAILED_REASON

CHECKOUT_URL = "https://checkout.paystack.com/test-session"


class _FakePaystackProvider:
    name = "paystack"

    def initiate_payment(self, payment, callback_url=None):
        ref = f"PT-{payment.idempotency_key}"
        PaymentTransaction.objects.filter(pk=payment.pk).update(
            provider="paystack",
            provider_reference=ref,
            checkout_url=CHECKOUT_URL,
            provider_status="initialized",
        )
        payment.provider = "paystack"
        payment.provider_reference = ref
        payment.checkout_url = CHECKOUT_URL
        return {
            "checkout_url": CHECKOUT_URL,
            "provider_reference": ref,
            "next_step": "redirect_to_checkout",
        }

    def verify_payment(self, payment):
        return {"status": "pending", "message": "Waiting for payment completion."}


class _FailingProvider:
    name = "paystack"

    def __init__(self, exc):
        self.exc = exc

    def initiate_payment(self, payment, callback_url=None):
        raise self.exc


class PaymentAttemptReservationTests(TestCase):
    """Attempts whose payment setup never completed must not block the balance."""

    def setUp(self):
        self.owner = get_user_model().objects.create_user(
            email="owner@example.test", password="unused-test-pass", full_name="Owner"
        )
        self.business = Business.objects.create(owner=self.owner, name="Test Studio")
        self.customer = Customer.objects.create(
            business=self.business,
            full_name="Customer",
            email="customer@example.test",
        )
        self.request = PaymentRequest.objects.create(
            business=self.business,
            customer=self.customer,
            description="Test request",
            total_amount=Decimal("1000.00"),
            currency="NGN",
        )
        self.client = APIClient()
        self.attempts_url = f"/api/v1/public/payment-requests/{self.request.public_id}/attempts/"

    def attempt(self, amount, key=None, extra=None):
        key = key or str(uuid.uuid4())
        payload = {"amount": amount, **(extra or {})}
        response = self.client.post(
            self.attempts_url, payload, format="json", HTTP_IDEMPOTENCY_KEY=key
        )
        return response, key

    def age(self, key, by=PROVISION_GRACE + timedelta(seconds=1)):
        PaymentTransaction.objects.filter(idempotency_key=key).update(
            created_at=timezone.now() - by
        )

    def txn(self, key):
        return PaymentTransaction.objects.get(idempotency_key=key)

    def test_provider_outage_reserves_balance_during_grace(self):
        failing = _FailingProvider(PaymentProviderError("down"))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            response, key = self.attempt("500.00")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(self.txn(key).status, PaymentTransaction.Status.PENDING)

        # Setup may still be retried, so the 500 stays reserved for now.
        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            response, _ = self.attempt("1000.00")
        self.assertEqual(response.status_code, 400)

    def test_retry_with_same_key_within_grace_finishes_setup(self):
        failing = _FailingProvider(PaymentProviderError("down"))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            _, key = self.attempt("500.00")
        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            response, _ = self.attempt("500.00", key=key)
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["checkout_url"], CHECKOUT_URL)

    def test_stale_unprovisioned_attempt_is_released(self):
        failing = _FailingProvider(PaymentProviderError("down"))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            _, stale_key = self.attempt("500.00")
        self.age(stale_key)

        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            response, _ = self.attempt("1000.00")

        self.assertEqual(response.status_code, 201)
        stale = self.txn(stale_key)
        self.assertEqual(stale.status, PaymentTransaction.Status.FAILED)
        self.assertEqual(stale.failure_reason, PROVISIONING_FAILED_REASON)

    def test_retry_of_released_attempt_asks_for_new_attempt(self):
        failing = _FailingProvider(PaymentProviderError("down"))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            _, key = self.attempt("500.00")
        self.age(key)

        ok_provider = MagicMock()
        with patch("apps.payments.views.get_payment_provider", return_value=ok_provider):
            response, _ = self.attempt("500.00", key=key)

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["next_step"], "start_new_attempt")
        ok_provider.initiate_payment.assert_not_called()

    def test_provisioned_attempt_keeps_reserving_after_grace(self):
        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            _, key = self.attempt("500.00")
        self.age(key)

        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            response, _ = self.attempt("1000.00")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(self.txn(key).status, PaymentTransaction.Status.PENDING)

    def test_non_retryable_setup_error_fails_attempt_immediately(self):
        failing = _FailingProvider(ValidationError("Currency mismatch."))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            response, key = self.attempt("500.00")

        self.assertEqual(response.status_code, 400)
        failed = self.txn(key)
        self.assertEqual(failed.status, PaymentTransaction.Status.FAILED)
        self.assertEqual(failed.failure_reason, "Currency mismatch.")

        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            response, _ = self.attempt("1000.00")
        self.assertEqual(response.status_code, 201)

    def test_verify_failed_attempt_reports_status_without_provider_call(self):
        failing = _FailingProvider(ValidationError("Currency mismatch."))
        with patch("apps.payments.views.get_payment_provider", return_value=failing):
            _, key = self.attempt("500.00")

        provider_mock = MagicMock()
        with patch("apps.payments.views.get_payment_provider", return_value=provider_mock):
            response = self.client.post(f"/api/v1/public/payment-transactions/{key}/verify/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["verification"]["status"], "failed")
        self.assertEqual(response.data["transaction"]["status"], "failed")
        provider_mock.verify_payment.assert_not_called()

    def test_demo_payment_initiation_and_completion(self):
        response, key = self.attempt("400.00", extra={"provider": "demo"})
        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["next_step"], "demo_authorization")
        self.assertEqual(response.data["payment"]["provider"], "demo")

        complete = self.client.post(
            f"/api/v1/public/payment-transactions/{key}/demo-complete/",
            {"outcome": "succeeded"},
            format="json",
        )
        self.assertEqual(complete.status_code, 200)
        self.assertEqual(complete.data["verification"]["status"], "succeeded")

        self.request.refresh_from_db()
        self.assertEqual(self.request.amount_paid, Decimal("400.00"))
        self.assertEqual(self.request.outstanding_amount, Decimal("600.00"))
        self.assertEqual(self.request.status, PaymentRequest.Status.PARTIALLY_PAID)

    def test_owner_can_record_manual_payment(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            f"/api/v1/payment-requests/{self.request.id}/record-payment/",
            {
                "amount": "1000.00",
                "channel": "bank_transfer",
                "reference": "GTB-12345",
                "notes": "Confirmed in bank alert",
            },
            format="json",
        )
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.data["transaction"]["provider"], "manual")
        self.assertEqual(res.data["transaction"]["status"], "succeeded")

        self.request.refresh_from_db()
        self.assertEqual(self.request.status, PaymentRequest.Status.PAID)
        self.assertEqual(self.request.outstanding_amount, Decimal("0.00"))

    def test_paystack_webhook_verifies_signature_and_reconciles(self):
        with patch("apps.payments.views.get_payment_provider", return_value=_FakePaystackProvider()):
            _, key = self.attempt("500.00")

        txn = self.txn(key)
        payload = json.dumps({
            "event": "charge.success",
            "data": {
                "reference": txn.provider_reference,
                "amount": 50000,
                "currency": "NGN",
                "channel": "card",
                "paid_at": "2026-12-30T12:00:00Z",
            },
        }).encode("utf-8")

        secret = "sk_test_paytrain_secret"
        sig = hmac.new(secret.encode("utf-8"), payload, hashlib.sha512).hexdigest()

        with patch.dict(os.environ, {"PAYSTACK_MODE": "TEST", "PAYSTACK_TEST_SECRET_KEY": secret}):
            bad = self.client.post(
                "/api/v1/webhooks/paystack/",
                data=payload,
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE="invalid",
            )
            self.assertEqual(bad.status_code, 401)

            good = self.client.post(
                "/api/v1/webhooks/paystack/",
                data=payload,
                content_type="application/json",
                HTTP_X_PAYSTACK_SIGNATURE=sig,
            )
            self.assertEqual(good.status_code, 200)

        txn.refresh_from_db()
        self.assertEqual(txn.status, PaymentTransaction.Status.SUCCEEDED)
        self.request.refresh_from_db()
        self.assertEqual(self.request.amount_paid, Decimal("500.00"))

    def test_installment_plan_and_payment_history_in_request_detail(self):
        plan_req = PaymentRequest.objects.create(
            business=self.business,
            customer=self.customer,
            description="Website build (3 months)",
            total_amount=Decimal("900.00"),
            currency="NGN",
            installment_plan=PaymentRequest.InstallmentPlan.THREE_MONTHS,
        )
        self.assertEqual(plan_req.suggested_installment_amount, Decimal("300.00"))

        self.client.force_authenticate(user=self.owner)
        self.client.post(
            f"/api/v1/payment-requests/{plan_req.id}/record-payment/",
            {"amount": "300.00", "channel": "bank_transfer", "reference": "INST-1"},
            format="json",
        )
        detail = self.client.get(f"/api/v1/payment-requests/{plan_req.id}/")
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data["installment_plan"], "3_months")
        self.assertEqual(detail.data["suggested_installment_amount"], "300.00")
        self.assertEqual(len(detail.data["transactions"]), 1)
        self.assertEqual(detail.data["transactions"][0]["provider_reference"], "INST-1")

    def test_sync_payment_request_endpoint_is_idempotent(self):
        self.business.integration_key = "pt_int_test_key"
        self.business.plan = Business.Plan.STARTER
        self.business.save(update_fields=["integration_key", "plan"])

        payload = {
            "reference": "INV-2026-0042",
            "description": "RoarInsight Custom Platform",
            "total_amount": "150000.00",
            "currency": "NGN",
            "installment_plan": "3_months",
            "customer": {"name": "Acme Ltd", "email": "billing@acme.test"},
        }
        unauth = self.client.post("/api/v1/integrations/sync-request/", payload, format="json")
        self.assertEqual(unauth.status_code, 401)

        # Starter plan is strictly gated from API sync.
        gated = self.client.post(
            "/api/v1/integrations/sync-request/",
            payload,
            format="json",
            HTTP_X_PAYTRAIN_INTEGRATION_KEY="pt_int_test_key",
        )
        self.assertEqual(gated.status_code, 403)

        self.business.plan = Business.Plan.SCALE
        self.business.save(update_fields=["plan"])

        first = self.client.post(
            "/api/v1/integrations/sync-request/",
            payload,
            format="json",
            HTTP_X_PAYTRAIN_INTEGRATION_KEY="pt_int_test_key",
        )
        self.assertEqual(first.status_code, 201)
        self.assertEqual(first.data["reference"], "INV-2026-0042")

        second = self.client.post(
            "/api/v1/integrations/sync-request/",
            payload,
            format="json",
            HTTP_X_PAYTRAIN_INTEGRATION_KEY="pt_int_test_key",
        )
        self.assertEqual(second.status_code, 200)
        self.assertEqual(second.data["public_id"], first.data["public_id"])
