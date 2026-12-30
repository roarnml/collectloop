from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    BankListView,
    BusinessBillingUpgradeView,
    BusinessBillingVerifyView,
    BusinessBillingView,
    BusinessIntegrationsRotateView,
    BusinessIntegrationsView,
    BusinessMemberDetailView,
    BusinessMemberListCreateView,
    BusinessViewSet,
    PlatformBusinessListView,
    PlatformBusinessToggleView,
)

router = DefaultRouter()
router.register("", BusinessViewSet, basename="business")

urlpatterns = [
    path(
        "banks/",
        BankListView.as_view(),
        name="bank-list",
    ),
    path(
        "platform/",
        PlatformBusinessListView.as_view(),
        name="platform-business-list",
    ),
    path(
        "platform/<int:business_id>/",
        PlatformBusinessToggleView.as_view(),
        name="platform-business-toggle",
    ),
    path(
        "<int:business_id>/members/",
        BusinessMemberListCreateView.as_view(),
        name="business-member-list",
    ),
    path(
        "<int:business_id>/members/<int:member_id>/",
        BusinessMemberDetailView.as_view(),
        name="business-member-detail",
    ),
    path(
        "<int:business_id>/integrations/",
        BusinessIntegrationsView.as_view(),
        name="business-integrations",
    ),
    path(
        "<int:business_id>/integrations/rotate/",
        BusinessIntegrationsRotateView.as_view(),
        name="business-integrations-rotate",
    ),
    path(
        "<int:business_id>/billing/",
        BusinessBillingView.as_view(),
        name="business-billing",
    ),
    path(
        "<int:business_id>/billing/upgrade/",
        BusinessBillingUpgradeView.as_view(),
        name="business-billing-upgrade",
    ),
    path(
        "<int:business_id>/billing/verify/",
        BusinessBillingVerifyView.as_view(),
        name="business-billing-verify",
    ),
    *router.urls,
]
