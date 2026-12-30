from decimal import Decimal
from django.contrib.auth import get_user_model
from django.test import TestCase
from rest_framework.test import APIClient

from apps.businesses.models import Business, BusinessMembership
from apps.customers.models import Customer
from apps.payment_requests.models import PaymentRequest

User = get_user_model()


class BusinessRoleManagementTests(TestCase):
    def setUp(self):
        self.owner = User.objects.create_user(
            email="owner@studio.test",
            password="password123",
            full_name="Studio Owner",
        )
        self.accountant = User.objects.create_user(
            email="books@studio.test",
            password="password123",
            full_name="Studio Accountant",
        )
        self.collector = User.objects.create_user(
            email="desk@studio.test",
            password="password123",
            full_name="Studio Collector",
        )
        self.platform_admin = User.objects.create_user(
            email="platform@paytrain.test",
            password="password123",
            full_name="PayTrain Admin",
            is_staff=True,
        )
        self.business = Business.objects.create(owner=self.owner, name="Studio One")
        BusinessMembership.objects.create(
            business=self.business,
            user=self.owner,
            role=BusinessMembership.Role.OWNER,
        )
        self.customer = Customer.objects.create(
            business=self.business,
            full_name="Client A",
            email="client@example.test",
        )
        self.req = PaymentRequest.objects.create(
            business=self.business,
            customer=self.customer,
            description="Retainer",
            total_amount=Decimal("500.00"),
            currency="NGN",
        )
        self.client = APIClient()

    def test_owner_can_invite_and_enforce_accountant_vs_collector_roles(self):
        self.business.plan = Business.Plan.GROWTH
        self.business.save(update_fields=["plan"])

        self.client.force_authenticate(user=self.owner)
        res = self.client.post(
            f"/api/v1/businesses/{self.business.id}/members/",
            {"email": self.accountant.email, "role": "accountant"},
            format="json",
        )
        self.assertEqual(res.status_code, 201)

        res2 = self.client.post(
            f"/api/v1/businesses/{self.business.id}/members/",
            {"email": self.collector.email, "role": "collector"},
            format="json",
        )
        self.assertEqual(res2.status_code, 201)

        # Accountant can read requests, but cannot create requests or record manual payments.
        self.client.force_authenticate(user=self.accountant)
        self.assertEqual(self.client.get("/api/v1/payment-requests/").status_code, 200)
        denied_create = self.client.post(
            "/api/v1/payment-requests/",
            {
                "business": self.business.id,
                "customer": self.customer.id,
                "description": "Blocked",
                "total_amount": "100.00",
                "currency": "NGN",
            },
            format="json",
        )
        self.assertEqual(denied_create.status_code, 403)
        denied_manual = self.client.post(
            f"/api/v1/payment-requests/{self.req.id}/record-payment/",
            {"amount": "100.00", "channel": "cash"},
            format="json",
        )
        self.assertEqual(denied_manual.status_code, 400)

        # Collector can record manual payments, but cannot manage team members.
        self.client.force_authenticate(user=self.collector)
        ok_manual = self.client.post(
            f"/api/v1/payment-requests/{self.req.id}/record-payment/",
            {"amount": "200.00", "channel": "cash"},
            format="json",
        )
        self.assertEqual(ok_manual.status_code, 201)
        denied_team = self.client.post(
            f"/api/v1/businesses/{self.business.id}/members/",
            {"email": "other@studio.test", "role": "manager"},
            format="json",
        )
        self.assertEqual(denied_team.status_code, 403)

    def test_platform_admin_endpoints_require_staff(self):
        self.client.force_authenticate(user=self.owner)
        self.assertEqual(self.client.get("/api/v1/businesses/platform/").status_code, 403)

        self.client.force_authenticate(user=self.platform_admin)
        res = self.client.get("/api/v1/businesses/platform/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(len(res.data), 1)
        self.assertEqual(res.data[0]["name"], "Studio One")

        toggle = self.client.patch(
            f"/api/v1/businesses/platform/{self.business.id}/",
            {"is_active": False},
            format="json",
        )
        self.assertEqual(toggle.status_code, 200)
        self.business.refresh_from_db()
        self.assertFalse(self.business.is_active)

    def test_owner_can_manage_and_rotate_business_integrations(self):
        self.client.force_authenticate(user=self.owner)
        res = self.client.get(f"/api/v1/businesses/{self.business.id}/integrations/")
        self.assertEqual(res.status_code, 200)
        self.assertTrue(res.data["integration_key"].startswith("pt_int_"))
        self.assertTrue(res.data["webhook_secret"].startswith("pt_whsec_"))

        patch_res = self.client.patch(
            f"/api/v1/businesses/{self.business.id}/integrations/",
            {
                "webhook_url": "https://example.com/webhooks/paytrain",
                "callback_url": "https://example.com/checkout/return",
            },
            format="json",
        )
        self.assertEqual(patch_res.status_code, 200)
        self.assertEqual(patch_res.data["webhook_url"], "https://example.com/webhooks/paytrain")

        old_key = res.data["integration_key"]
        rot = self.client.post(
            f"/api/v1/businesses/{self.business.id}/integrations/rotate/",
            {"target": "integration_key"},
            format="json",
        )
        self.assertEqual(rot.status_code, 200)
        self.assertNotEqual(rot.data["integration_key"], old_key)

    def test_starter_seat_limit_and_billing_upgrade_and_payout_settings(self):
        self.client.force_authenticate(user=self.owner)
        # Starter allows 1 member (the owner). Inviting another should return 403.
        blocked = self.client.post(
            f"/api/v1/businesses/{self.business.id}/members/",
            {"email": "extra@studio.test", "role": "manager"},
            format="json",
        )
        self.assertEqual(blocked.status_code, 403)

        # Upgrade via Demo Sandbox (no Paystack key in test env) to Scale.
        up = self.client.post(
            f"/api/v1/businesses/{self.business.id}/billing/upgrade/",
            {"plan": "scale"},
            format="json",
        )
        self.assertEqual(up.status_code, 200)
        self.assertEqual(up.data["plan"], "scale")

        # Now inviting succeeds and platform fee is 50 bps (0.5%).
        allowed = self.client.post(
            f"/api/v1/businesses/{self.business.id}/members/",
            {"email": "extra@studio.test", "role": "manager"},
            format="json",
        )
        self.assertEqual(allowed.status_code, 201)

        payout = self.client.patch(
            f"/api/v1/businesses/{self.business.id}/billing/",
            {
                "paystack_subaccount_code": "ACCT_test123",
                "settlement_bank_name": "GTBank",
                "settlement_account_number": "0123456789",
                "settlement_account_name": "Studio One Ltd",
            },
            format="json",
        )
        self.assertEqual(payout.status_code, 200)
        self.assertEqual(payout.data["paystack_subaccount_code"], "ACCT_test123")
        self.assertEqual(payout.data["platform_fee_bps"], 50)

    def test_new_user_without_business_can_list_businesses_empty(self):
        new_user = User.objects.create_user(
            email="fresh@studio.test",
            password="password123",
            full_name="Fresh User",
        )
        self.client.force_authenticate(user=new_user)
        res = self.client.get("/api/v1/businesses/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data, [])
