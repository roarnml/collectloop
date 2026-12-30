from decimal import Decimal
import secrets

from django.contrib.auth import get_user_model
from django.db.models import Count, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404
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
