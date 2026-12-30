from decimal import Decimal

from rest_framework import serializers

from apps.payment_requests.models import PaymentRequest
from .models import PaymentTransaction


class PublicPaymentRequestSerializer(serializers.ModelSerializer):
    business_name = serializers.CharField(
        source="business.name",
        read_only=True,
    )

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

    class Meta:
        model = PaymentRequest
        fields = [
            "public_id",
            "reference",
            "business_name",
            "description",
            "total_amount",
            "currency",
            "due_date",
            "installment_plan",
            "suggested_installment_amount",
            "status",
            "amount_paid",
            "outstanding_amount",
        ]
        read_only_fields = fields


class PaymentAttemptSerializer(serializers.ModelSerializer):
    class Meta:
        model = PaymentTransaction
        fields = [
            "idempotency_key",
            "provider",
            "provider_reference",
            "checkout_url",
            "amount",
            "currency",
            "status",
            "provider_status",
            "created_at",
            "verified_at",
        ]
        read_only_fields = fields


class CreatePaymentAttemptSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    callback_url = serializers.URLField(required=False, allow_blank=True)
    provider = serializers.ChoiceField(
        choices=["paystack", "demo"],
        required=False,
    )


class DemoCompleteSerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(
        choices=["succeeded", "failed"],
        default="succeeded",
    )


class RecordManualPaymentSerializer(serializers.Serializer):
    amount = serializers.DecimalField(
        max_digits=14,
        decimal_places=2,
        min_value=Decimal("0.01"),
    )
    channel = serializers.ChoiceField(
        choices=["bank_transfer", "cash", "pos", "other"],
        default="bank_transfer",
    )
    reference = serializers.CharField(max_length=120, required=False, allow_blank=True)
    notes = serializers.CharField(max_length=500, required=False, allow_blank=True)
