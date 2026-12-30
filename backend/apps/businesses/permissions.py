from django.db.models import Q
from rest_framework.permissions import BasePermission

from .models import Business, BusinessMembership


ROLE_READ = {
    BusinessMembership.Role.OWNER,
    BusinessMembership.Role.MANAGER,
    BusinessMembership.Role.ACCOUNTANT,
    BusinessMembership.Role.COLLECTOR,
}
ROLE_WRITE_REQUESTS = {
    BusinessMembership.Role.OWNER,
    BusinessMembership.Role.MANAGER,
    BusinessMembership.Role.COLLECTOR,
}
ROLE_WRITE_CUSTOMERS = {
    BusinessMembership.Role.OWNER,
    BusinessMembership.Role.MANAGER,
}
ROLE_COLLECT_MANUAL = {
    BusinessMembership.Role.OWNER,
    BusinessMembership.Role.MANAGER,
    BusinessMembership.Role.COLLECTOR,
}
ROLE_ADMIN_WORKSPACE = {
    BusinessMembership.Role.OWNER,
}


def get_user_businesses(user):
    if not user or not user.is_authenticated:
        return Business.objects.none()
    return Business.objects.filter(
        Q(owner=user)
        | Q(memberships__user=user, memberships__is_active=True)
    ).distinct()


def get_user_role(user, business):
    if not user or not user.is_authenticated or business is None:
        return None
    if business.owner_id == user.id:
        return BusinessMembership.Role.OWNER
    membership = BusinessMembership.objects.filter(
        business=business,
        user=user,
        is_active=True,
    ).first()
    return membership.role if membership else None


def user_has_role(user, business, allowed_roles):
    role = get_user_role(user, business)
    return role in allowed_roles


class IsPlatformAdmin(BasePermission):
    message = "Platform administrator access is required."

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


class HasBusinessRole(BasePermission):
    """
    Centralized role check for workspace ViewSets.
    Views define `role_map` (action -> allowed role set) or `allowed_roles`.
    """

    def has_permission(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return False
        role_map = getattr(view, "role_map", None)
        if role_map is not None:
            allowed = role_map.get(getattr(view, "action", None), ROLE_READ)
        else:
            allowed = getattr(view, "allowed_roles", ROLE_READ)

        # Object-level check enforces the specific business; for list/create we
        # verify the user belongs to at least one business with an allowed role
        # (unless the view explicitly allows users with no business yet, e.g. BusinessViewSet).
        action = getattr(view, "action", None)
        if getattr(view, "allow_create_without_membership", False) and action in ("list", "create"):
            return True

        has_owner = Business.objects.filter(owner=request.user).exists()
        if has_owner and BusinessMembership.Role.OWNER in allowed:
            return True
        return BusinessMembership.objects.filter(
            user=request.user,
            is_active=True,
            role__in=allowed,
        ).exists()

    def has_object_permission(self, request, view, obj):
        business = obj if isinstance(obj, Business) else getattr(obj, "business", None)
        role_map = getattr(view, "role_map", None)
        if role_map is not None:
            allowed = role_map.get(getattr(view, "action", None), ROLE_READ)
        else:
            allowed = getattr(view, "allowed_roles", ROLE_READ)
        return user_has_role(request.user, business, allowed)
