"""Authentication API URL configuration."""

from django.urls import path

from .views import (
    LoginView,
    LogoutView,
    MeView,
    PushPublicKeyView,
    PushSubscriptionDetailView,
    PushSubscriptionListView,
    RegisterView,
)

urlpatterns = [
    path("register/", RegisterView.as_view(), name="api-register"),
    path("login/", LoginView.as_view(), name="api-login"),
    path("logout/", LogoutView.as_view(), name="api-logout"),
    path("me/", MeView.as_view(), name="api-me"),
    path(
        "push-public-key/",
        PushPublicKeyView.as_view(),
        name="api-push-public-key",
    ),
    path(
        "push-subscriptions/",
        PushSubscriptionListView.as_view(),
        name="api-push-subscriptions",
    ),
    path(
        "push-subscriptions/<int:pk>/",
        PushSubscriptionDetailView.as_view(),
        name="api-push-subscription-detail",
    ),
]
