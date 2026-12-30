from django.db import transaction

from rest_framework import viewsets

from apps.businesses.permissions import (
    ROLE_READ,
    ROLE_WRITE_REQUESTS,
    HasBusinessRole,
    get_user_businesses,
)
from .models import PaymentRequest
from .serializers import PaymentRequestSerializer


class PaymentRequestViewSet(viewsets.ModelViewSet):
    serializer_class = PaymentRequestSerializer
    permission_classes = [HasBusinessRole]
    role_map = {
        "list": ROLE_READ,
        "retrieve": ROLE_READ,
        "create": ROLE_WRITE_REQUESTS,
        "update": ROLE_WRITE_REQUESTS,
        "partial_update": ROLE_WRITE_REQUESTS,
        "destroy": ROLE_WRITE_REQUESTS,
    }

    def get_queryset(self):
        queryset = PaymentRequest.objects.filter(
            business__in=get_user_businesses(self.request.user)
        )

        # Lock the payment request during modifications.
        # This coordinates updates/deletions with payment initiation.
        if self.action in ["update", "partial_update", "destroy"]:
            return queryset.select_for_update()

        return queryset.select_related(
            "business",
            "customer",
        ).prefetch_related("transactions")

    @transaction.atomic
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @transaction.atomic
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @transaction.atomic
    def destroy(self, request, *args, **kwargs):
        return super().destroy(request, *args, **kwargs)
