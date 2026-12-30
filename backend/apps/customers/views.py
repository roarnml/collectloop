from rest_framework import viewsets

from apps.businesses.permissions import (
    ROLE_READ,
    ROLE_WRITE_CUSTOMERS,
    HasBusinessRole,
    get_user_businesses,
)
from .models import Customer
from .serializers import CustomerSerializer


class CustomerViewSet(viewsets.ModelViewSet):
    serializer_class = CustomerSerializer
    permission_classes = [HasBusinessRole]
    role_map = {
        "list": ROLE_READ,
        "retrieve": ROLE_READ,
        "create": ROLE_WRITE_CUSTOMERS,
        "update": ROLE_WRITE_CUSTOMERS,
        "partial_update": ROLE_WRITE_CUSTOMERS,
        "destroy": ROLE_WRITE_CUSTOMERS,
    }

    def get_queryset(self):
        return Customer.objects.filter(
            business__in=get_user_businesses(self.request.user)
        )
