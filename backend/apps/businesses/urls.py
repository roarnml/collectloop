from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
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
    *router.urls,
]
