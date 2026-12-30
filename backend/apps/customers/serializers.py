
from rest_framework import serializers
from apps.businesses.permissions import ROLE_WRITE_CUSTOMERS, user_has_role
from .models import Customer


class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = [
            "id",
            "business",
            "full_name",
            "email",
            "phone",
            "created_at",
        ]
        read_only_fields = ["id", "created_at"]

    def validate_business(self, business):
        if not user_has_role(self.context["request"].user, business, ROLE_WRITE_CUSTOMERS):
            raise serializers.ValidationError(
                "You do not have permission to manage customers for this business."
            )
        return business
