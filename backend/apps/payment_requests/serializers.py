
from decimal import Decimal

from rest_framework import serializers

from apps.businesses.permissions import ROLE_WRITE_REQUESTS, user_has_role
from apps.payments.models import PaymentTransaction
from .models import PaymentRequest


class PaymentTransactionSummarySerializer(serializers.ModelSerializer):
    channel = serializers.SerializerMethodField()
    notes = serializers.SerializerMethodField()
    fees_minor = serializers.SerializerMethodField()

    class Meta:
        model = PaymentTransaction
        fields = [
            "idempotency_key",
            "provider",
            "provider_reference",
            "amount",
            "currency",
            "status",
            "provider_status",
            "failure_reason",
            "channel",
            "notes",
            "fees_minor",
            "created_at",
            "verified_at",
        ]
        read_only_fields = fields

    def get_channel(self, obj):
        payload = obj.raw_payload or {}
        return payload.get("channel") or ""

    def get_notes(self, obj):
        payload = obj.raw_payload or {}
        return payload.get("notes") or ""

    def get_fees_minor(self, obj):
        payload = obj.raw_payload or {}
        fees = payload.get("fees")
        return int(fees) if isinstance(fees, (int, float)) else None


class PaymentRequestSerializer(serializers.ModelSerializer):
    amount_paid = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )

    outstanding_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )

    suggested_installment_amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        read_only=True,
    )

    transactions = PaymentTransactionSummarySerializer(
        many=True,
        read_only=True,
    )

    class Meta:
        model = PaymentRequest

        fields = [
            "id",
            "public_id",
            "reference",
            "business",
            "customer",
            "description",
            "total_amount",
            "currency",
            "due_date",
            "installment_plan",
            "suggested_installment_amount",
            "status",
            "amount_paid",
            "outstanding_amount",
            "transactions",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "public_id",
            "reference",
            "suggested_installment_amount",
            "status",
            "amount_paid",
            "outstanding_amount",
            "transactions",
            "created_at",
        ]

    def validate_total_amount(self, value):
        if value <= Decimal("0.00"):
            raise serializers.ValidationError(
                "Payment amount must be greater than zero."
            )

        return value

    def validate_currency(self, value):
        value = value.strip().upper()

        if len(value) != 3 or not value.isalpha() or not value.isascii():
            raise serializers.ValidationError(
                "Currency must be a valid three-letter currency code."
            )

        return value

    def validate(self, attrs):
        request = self.context.get("request")

        if request is None or not request.user.is_authenticated:
            raise serializers.ValidationError(
                "Authentication is required to manage payment requests."
            )

        business = attrs.get(
            "business",
            getattr(self.instance, "business", None),
        )

        customer = attrs.get(
            "customer",
            getattr(self.instance, "customer", None),
        )

        if business is None:
            raise serializers.ValidationError({
                "business": "A business is required."
            })

        if not user_has_role(request.user, business, ROLE_WRITE_REQUESTS):
            raise serializers.ValidationError({
                "business": "You do not have permission to manage payment requests for this business."
            })

        if customer is None:
            raise serializers.ValidationError({
                "customer": "A customer is required."
            })

        if customer.business_id != business.id:
            raise serializers.ValidationError({
                "customer": (
                    "This customer does not belong to this business."
                )
            })

        if self.instance and self.instance.transactions.exists():
            raise serializers.ValidationError(
                "A payment request with payment attempts cannot be edited."
            )

        return attrs
