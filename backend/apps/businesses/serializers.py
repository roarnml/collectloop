from decimal import Decimal
from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Business, BusinessMembership
from .permissions import get_user_role


class BusinessSerializer(serializers.ModelSerializer):
    my_role = serializers.SerializerMethodField()

    class Meta:
        model = Business

        fields = [
            "id",
            "name",
            "description",
            "email",
            "phone",
            "address",
            "is_active",
            "plan",
            "platform_fee_bps",
            "my_role",
            "created_at",
        ]

        read_only_fields = [
            "id",
            "is_active",
            "plan",
            "platform_fee_bps",
            "my_role",
            "created_at",
        ]

        extra_kwargs = {
            "name": {"required": True},
        }

    def get_my_role(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return None
        return get_user_role(request.user, obj)


class BusinessMemberSerializer(serializers.ModelSerializer):
    email = serializers.EmailField(source="user.email", read_only=True)
    full_name = serializers.CharField(source="user.full_name", read_only=True)

    class Meta:
        model = BusinessMembership
        fields = [
            "id",
            "user",
            "email",
            "full_name",
            "role",
            "is_active",
            "created_at",
        ]
        read_only_fields = ["id", "user", "email", "full_name", "created_at"]


class AddBusinessMemberSerializer(serializers.Serializer):
    email = serializers.EmailField()
    full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)
    role = serializers.ChoiceField(
        choices=BusinessMembership.Role.choices,
        default=BusinessMembership.Role.MANAGER,
    )

    def validate_email(self, value):
        return value.strip().lower()


class UpdateBusinessMemberSerializer(serializers.Serializer):
    role = serializers.ChoiceField(choices=BusinessMembership.Role.choices, required=False)
    is_active = serializers.BooleanField(required=False)


class PlatformBusinessSerializer(serializers.ModelSerializer):
    owner_email = serializers.EmailField(source="owner.email", read_only=True)
    request_count = serializers.IntegerField(read_only=True)
    collected_total = serializers.SerializerMethodField()

    class Meta:
        model = Business
        fields = [
            "id",
            "name",
            "owner_email",
            "plan",
            "is_active",
            "request_count",
            "collected_total",
            "created_at",
        ]
        read_only_fields = fields

    def get_collected_total(self, obj):
        total = getattr(obj, "collected_total_annotated", None)
        return str((total or Decimal("0.00")).quantize(Decimal("0.01")))


class BusinessBillingSerializer(serializers.ModelSerializer):
    platform_fee_bps = serializers.IntegerField(read_only=True)
    max_team_members = serializers.IntegerField(read_only=True, allow_null=True)

    class Meta:
        model = Business
        fields = [
            "plan",
            "plan_expires_at",
            "platform_fee_bps",
            "max_team_members",
            "paystack_subaccount_code",
            "settlement_bank_name",
            "settlement_account_number",
            "settlement_account_name",
        ]
        read_only_fields = ["plan", "plan_expires_at", "platform_fee_bps", "max_team_members"]


class BusinessIntegrationsSerializer(serializers.ModelSerializer):
    class Meta:
        model = Business
        fields = [
            "integration_key",
            "webhook_secret",
            "webhook_url",
            "callback_url",
        ]
        read_only_fields = ["integration_key", "webhook_secret"]
