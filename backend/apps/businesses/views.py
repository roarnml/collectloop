from datetime import timedelta
from decimal import Decimal
import secrets

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
from django.utils import timezone
import requests
from rest_framework import status, viewsets
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Business, BusinessMembership
from .permissions import (
    ROLE_ADMIN_WORKSPACE,
    ROLE_READ,
    HasBusinessRole,
    IsPlatformAdmin,
    get_user_businesses,
    user_has_role,
)
from .serializers import (
    AddBusinessMemberSerializer,
    BusinessBillingSerializer,
    BusinessIntegrationsSerializer,
    BusinessMemberSerializer,
    BusinessSerializer,
    PlatformBusinessSerializer,
    UpdateBusinessMemberSerializer,
)

User = get_user_model()


class BusinessViewSet(viewsets.ModelViewSet):
    serializer_class = BusinessSerializer
    permission_classes = [IsAuthenticated, HasBusinessRole]
    allow_create_without_membership = True
    role_map = {
        "list": ROLE_READ,
        "retrieve": ROLE_READ,
        "update": ROLE_ADMIN_WORKSPACE,
        "partial_update": ROLE_ADMIN_WORKSPACE,
        "destroy": ROLE_ADMIN_WORKSPACE,
    }

    def get_queryset(self):
        return get_user_businesses(self.request.user)

    def perform_create(self, serializer):
        business = serializer.save(owner=self.request.user)
        BusinessMembership.objects.get_or_create(
            business=business,
            user=self.request.user,
            defaults={"role": BusinessMembership.Role.OWNER, "is_active": True},
        )


class BusinessMemberListCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_READ):
            return Response({"detail": "You do not have access to this business."}, status=status.HTTP_403_FORBIDDEN)

        # Ensure owner always has a membership record visible in the team list.
        BusinessMembership.objects.get_or_create(
            business=business,
            user=business.owner,
            defaults={"role": BusinessMembership.Role.OWNER, "is_active": True},
        )
        members = BusinessMembership.objects.filter(business=business).select_related("user")
        return Response(BusinessMemberSerializer(members, many=True).data)

    def post(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response({"detail": "Only business owners can manage team members."}, status=status.HTTP_403_FORBIDDEN)

        serializer = AddBusinessMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        role = serializer.validated_data["role"]
        full_name = (serializer.validated_data.get("full_name") or "").strip()

        max_members = business.max_team_members
        existing_member = BusinessMembership.objects.filter(business=business, user__email=email).first()
        if max_members is not None and existing_member is None:
            current_count = BusinessMembership.objects.filter(business=business, is_active=True).count()
            if current_count == 0:
                current_count = 1  # owner
            if current_count >= max_members:
                return Response(
                    {
                        "detail": (
                            f"Your {business.get_plan_display()} plan allows up to {max_members} team member(s). "
                            "Upgrade your plan in Plans & payouts to add more teammates."
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

        user = User.objects.filter(email=email).first()
        created_user = False
        if user is None:
            user = User.objects.create_user(
                email=email,
                full_name=full_name or email.split("@")[0],
                password=secrets.token_urlsafe(16),
            )
            created_user = True

        membership, _ = BusinessMembership.objects.update_or_create(
            business=business,
            user=user,
            defaults={"role": role, "is_active": True},
        )
        data = BusinessMemberSerializer(membership).data
        data["account_created"] = created_user
        return Response(data, status=status.HTTP_201_CREATED)


class BusinessMemberDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def patch(self, request, business_id, member_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response({"detail": "Only business owners can update team roles."}, status=status.HTTP_403_FORBIDDEN)

        membership = get_object_or_404(BusinessMembership, id=member_id, business=business)
        serializer = UpdateBusinessMemberSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        if membership.user_id == business.owner_id and serializer.validated_data.get("role") not in (None, BusinessMembership.Role.OWNER):
            return Response(
                {"detail": "The primary business owner's role cannot be downgraded."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if "role" in serializer.validated_data:
            membership.role = serializer.validated_data["role"]
        if "is_active" in serializer.validated_data:
            if membership.user_id == business.owner_id and not serializer.validated_data["is_active"]:
                return Response(
                    {"detail": "The primary business owner cannot be deactivated."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            membership.is_active = serializer.validated_data["is_active"]

        membership.save()
        return Response(BusinessMemberSerializer(membership).data)

    def delete(self, request, business_id, member_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response({"detail": "Only business owners can remove team members."}, status=status.HTTP_403_FORBIDDEN)

        membership = get_object_or_404(BusinessMembership, id=member_id, business=business)
        if membership.user_id == business.owner_id:
            return Response(
                {"detail": "The primary business owner cannot be removed."},
                status=status.HTTP_400_BAD_REQUEST,
            )
        membership.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PlatformBusinessListView(APIView):
    permission_classes = [IsPlatformAdmin]

    def get(self, request):
        businesses = (
            Business.objects.select_related("owner")
            .annotate(
                request_count=Count("payment_requests", distinct=True),
                collected_total_annotated=Coalesce(
                    Sum(
                        "payment_requests__transactions__amount",
                        filter=Q(payment_requests__transactions__status="succeeded"),
                    ),
                    Value(Decimal("0.00")),
                ),
            )
            .order_by("-created_at")
        )
        return Response(PlatformBusinessSerializer(businesses, many=True).data)


class PlatformBusinessToggleView(APIView):
    permission_classes = [IsPlatformAdmin]

    def patch(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        is_active = request.data.get("is_active")
        if not isinstance(is_active, bool):
            return Response({"detail": "is_active boolean is required."}, status=status.HTTP_400_BAD_REQUEST)
        business.is_active = is_active
        business.save(update_fields=["is_active", "updated_at"])
        return Response({"id": business.id, "is_active": business.is_active})


def _ensure_integration_keys(business, force_rotate=None):
    changed = False
    if not business.integration_key or force_rotate in ("all", "integration_key"):
        business.integration_key = f"pt_int_{secrets.token_hex(20)}"
        changed = True
    if not business.webhook_secret or force_rotate in ("all", "webhook_secret"):
        business.webhook_secret = f"pt_whsec_{secrets.token_hex(20)}"
        changed = True
    if changed:
        business.save(update_fields=["integration_key", "webhook_secret", "updated_at"])


class BusinessIntegrationsView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can view integration keys."},
                status=status.HTTP_403_FORBIDDEN,
            )
        _ensure_integration_keys(business)
        return Response(BusinessIntegrationsSerializer(business).data)

    def patch(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can update integration settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        _ensure_integration_keys(business)
        serializer = BusinessIntegrationsSerializer(business, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)


class BusinessIntegrationsRotateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can rotate integration keys."},
                status=status.HTTP_403_FORBIDDEN,
            )
        target = request.data.get("target", "all")
        if target not in ("all", "integration_key", "webhook_secret"):
            return Response({"detail": "Invalid rotation target."}, status=status.HTTP_400_BAD_REQUEST)
        _ensure_integration_keys(business, force_rotate=target)
        return Response(BusinessIntegrationsSerializer(business).data)


class BusinessBillingView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, business_id):
        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can view billing and payouts."},
                status=status.HTTP_403_FORBIDDEN,
            )
        active_members = BusinessMembership.objects.filter(business=business, is_active=True).count() or 1
        data = BusinessBillingSerializer(business).data
        data["active_members"] = active_members
        data["plans"] = [
            {
                "id": Business.Plan.STARTER,
                "name": "Starter",
                "price_ngn": 0,
                "fee_bps": 150,
                "max_members": 1,
                "api_sync": False,
            },
            {
                "id": Business.Plan.GROWTH,
                "name": "Growth",
                "price_ngn": 15000,
                "fee_bps": 75,
                "max_members": 10,
                "api_sync": False,
            },
            {
                "id": Business.Plan.SCALE,
                "name": "Scale & API",
                "price_ngn": 45000,
                "fee_bps": 50,
                "max_members": None,
                "api_sync": True,
            },
        ]
        return Response(data)

    def patch(self, request, business_id):
        from apps.payments.providers.paystack import create_paystack_subaccount

        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can update payout settings."},
                status=status.HTTP_403_FORBIDDEN,
            )
        prev_account = business.settlement_account_number
        prev_bank = business.settlement_bank_name

        serializer = BusinessBillingSerializer(business, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        bank_code = (request.data.get("settlement_bank_code") or "").strip()
        account_changed = (
            business.settlement_account_number != prev_account
            or business.settlement_bank_name != prev_bank
        )
        if bank_code and business.settlement_account_number and (not business.paystack_subaccount_code or account_changed):
            sub_code = create_paystack_subaccount(
                business_name=business.name,
                bank_code=bank_code,
                account_number=business.settlement_account_number,
                fee_bps=business.platform_fee_bps,
            )
            if sub_code:
                business.paystack_subaccount_code = sub_code
                business.save(update_fields=["paystack_subaccount_code", "updated_at"])

        return Response(BusinessBillingSerializer(business).data)


class BankListView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, _request):
        from apps.payments.providers.paystack import list_paystack_banks

        return Response(list_paystack_banks())


class BusinessBillingUpgradeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, business_id):
        from apps.payments.providers.paystack import PAYSTACK_BASE_URL, get_paystack_secret_key

        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response(
                {"detail": "Only business owners can upgrade workspace plans."},
                status=status.HTTP_403_FORBIDDEN,
            )

        target_plan = request.data.get("plan")
        if target_plan not in (Business.Plan.STARTER, Business.Plan.GROWTH, Business.Plan.SCALE):
            return Response({"detail": "Invalid plan selected."}, status=status.HTTP_400_BAD_REQUEST)

        price_ngn = Business.PLAN_CONFIG[target_plan]["price_ngn"]
        if price_ngn == 0:
            business.plan = Business.Plan.STARTER
            business.plan_expires_at = None
            business.save(update_fields=["plan", "plan_expires_at", "updated_at"])
            return Response({"mode": "instant", "plan": business.plan})

        secret = get_paystack_secret_key()
        if not secret:
            # Demo Sandbox mode: activate immediately so prospects/testers can verify plan upgrades.
            business.plan = target_plan
            business.plan_expires_at = timezone.now() + timedelta(days=30)
            business.save(update_fields=["plan", "plan_expires_at", "updated_at"])
            return Response(
                {
                    "mode": "demo",
                    "plan": business.plan,
                    "plan_expires_at": business.plan_expires_at,
                }
            )

        callback_url = (request.data.get("callback_url") or "").strip()
        reference = f"PT-PLAN-{business.id}-{target_plan}-{secrets.token_hex(4).upper()}"
        payload = {
            "email": business.email or request.user.email,
            "amount": price_ngn * 100,
            "currency": "NGN",
            "reference": reference,
            "metadata": {
                "business_id": business.id,
                "target_plan": target_plan,
                "billing_type": "paytrain_subscription",
            },
        }
        if callback_url:
            payload["callback_url"] = callback_url

        try:
            resp = requests.post(
                f"{PAYSTACK_BASE_URL}/transaction/initialize",
                json=payload,
                headers={"Authorization": f"Bearer {secret}", "Content-Type": "application/json"},
                timeout=15,
            )
            body = resp.json()
        except (requests.RequestException, ValueError):
            return Response(
                {"detail": "Unable to reach Paystack for plan upgrade."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        if resp.status_code >= 400 or not body.get("status"):
            return Response(
                {"detail": body.get("message") or "Paystack rejected plan upgrade."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {
                "mode": "paystack",
                "authorization_url": body["data"]["authorization_url"],
                "reference": body["data"]["reference"],
            }
        )


class BusinessBillingVerifyView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, business_id):
        from apps.payments.providers.paystack import PAYSTACK_BASE_URL, get_paystack_secret_key

        business = get_object_or_404(Business, id=business_id)
        if not user_has_role(request.user, business, ROLE_ADMIN_WORKSPACE):
            return Response({"detail": "Only business owners can verify billing."}, status=status.HTTP_403_FORBIDDEN)

        reference = (request.data.get("reference") or "").strip()
        if not reference:
            return Response({"detail": "Payment reference is required."}, status=status.HTTP_400_BAD_REQUEST)

        secret = get_paystack_secret_key()
        if not secret:
            return Response({"detail": "Paystack is not configured."}, status=status.HTTP_400_BAD_REQUEST)

        try:
            resp = requests.get(
                f"{PAYSTACK_BASE_URL}/transaction/verify/{reference}",
                headers={"Authorization": f"Bearer {secret}"},
                timeout=15,
            )
            body = resp.json()
        except (requests.RequestException, ValueError):
            return Response({"detail": "Unable to verify with Paystack."}, status=status.HTTP_503_SERVICE_UNAVAILABLE)

        data = body.get("data") or {}
        if not body.get("status") or data.get("status") != "success":
            return Response({"detail": "Plan payment has not succeeded yet."}, status=status.HTTP_400_BAD_REQUEST)

        meta = data.get("metadata") or {}
        target_plan = meta.get("target_plan")
        if str(meta.get("business_id")) != str(business.id) or target_plan not in Business.PLAN_CONFIG:
            return Response({"detail": "Payment metadata does not match this business."}, status=status.HTTP_400_BAD_REQUEST)

        expected_minor = Business.PLAN_CONFIG[target_plan]["price_ngn"] * 100
        if int(data.get("amount") or 0) < expected_minor:
            return Response({"detail": "Paid amount is less than the plan price."}, status=status.HTTP_400_BAD_REQUEST)

        business.plan = target_plan
        business.plan_expires_at = timezone.now() + timedelta(days=30)
        business.save(update_fields=["plan", "plan_expires_at", "updated_at"])
        return Response({"plan": business.plan, "plan_expires_at": business.plan_expires_at})
