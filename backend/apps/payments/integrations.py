import hmac
import os
from decimal import Decimal

from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.businesses.models import Business
from apps.customers.models import Customer
from apps.payment_requests.models import PaymentRequest


class SyncCustomerInputSerializer(serializers.Serializer):
    name = serializers.CharField(max_length=150)
    email = serializers.EmailField(required=False, allow_blank=True, default="")
    phone = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")


class SyncPaymentRequestInputSerializer(serializers.Serializer):
    reference = serializers.CharField(max_length=30)
    description = serializers.CharField(max_length=255)
    total_amount = serializers.DecimalField(max_digits=14, decimal_places=2, min_value=Decimal("0.01"))
    currency = serializers.CharField(max_length=3, default="NGN")
    due_date = serializers.DateField(required=False, allow_null=True)
    installment_plan = serializers.ChoiceField(
        choices=PaymentRequest.InstallmentPlan.choices,
        default=PaymentRequest.InstallmentPlan.ONE_OFF,
    )
    customer = SyncCustomerInputSerializer()


class SyncPaymentRequestView(APIView):
    """
    Idempotently sync an external invoice (e.g. from roarinsightcorp.com)
    into PayTrain as a Customer + PaymentRequest.
    """

    permission_classes = [AllowAny]

    def _resolve_business(self, request):
        if request.user and request.user.is_authenticated:
            return Business.objects.filter(owner=request.user).first()

        provided_key = request.headers.get("X-PayTrain-Integration-Key", "").strip()
        if not provided_key:
            return None

        candidate = Business.objects.filter(
            integration_key=provided_key,
            is_active=True,
        ).first()
        if candidate and hmac.compare_digest(candidate.integration_key, provided_key):
            return candidate
        return None

    def post(self, request):
        business = self._resolve_business(request)
        if business is None:
            return Response(
                {"detail": "Authentication or valid X-PayTrain-Integration-Key required."},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if business.plan != Business.Plan.SCALE:
            return Response(
                {
                    "detail": (
                        "API invoice sync requires the Scale & API plan. "
                        "Upgrade in Plans & payouts to enable Sync API access."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        serializer = SyncPaymentRequestInputSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        reference = data["reference"].strip()
        existing = PaymentRequest.objects.filter(
            business=business,
            reference=reference,
        ).first()

        if existing is not None:
            return Response(
                {
                    "id": existing.id,
                    "public_id": str(existing.public_id),
                    "reference": existing.reference,
                    "status": existing.status,
                    "total_amount": str(existing.total_amount),
                    "amount_paid": str(existing.amount_paid),
                    "outstanding_amount": str(existing.outstanding_amount),
                    "currency": existing.currency,
                    "pay_path": f"/pay/{existing.public_id}",
                },
                status=status.HTTP_200_OK,
            )

        cust_data = data["customer"]
        email = (cust_data.get("email") or "").strip()
        customer = None
        if email:
            customer = Customer.objects.filter(business=business, email=email).first()
        if customer is None:
            customer = Customer.objects.create(
                business=business,
                full_name=cust_data["name"].strip(),
                email=email,
                phone=(cust_data.get("phone") or "").strip(),
            )

        payment_request = PaymentRequest.objects.create(
            business=business,
            customer=customer,
            reference=reference,
            description=data["description"].strip(),
            total_amount=data["total_amount"],
            currency=data["currency"].strip().upper(),
            due_date=data.get("due_date"),
            installment_plan=data["installment_plan"],
        )

        return Response(
            {
                "id": payment_request.id,
                "public_id": str(payment_request.public_id),
                "reference": payment_request.reference,
                "status": payment_request.status,
                "total_amount": str(payment_request.total_amount),
                "amount_paid": str(payment_request.amount_paid),
                "outstanding_amount": str(payment_request.outstanding_amount),
                "currency": payment_request.currency,
                "pay_path": f"/pay/{payment_request.public_id}",
            },
            status=status.HTTP_201_CREATED,
        )
