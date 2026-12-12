from django.urls import path
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenRefreshView,
)

from . import views

urlpatterns = [
    path("login/", views.LoginView.as_view(), name="login"),
    # Returns a new access token and a new refresh token; the old refresh token is blacklisted
    path("refresh/", views.RefreshTokenView.as_view(), name="refresh-token"),
    # Blacklists the refresh token, so it can't be used again
    path("logout/", views.LogoutTokenView.as_view(), name="logout"),
    path("accept_invite/", views.AcceptInviteView.as_view(), name="accept-invite"),
    path("me/", views.MeView.as_view(), name="me"),
    path(
        "change_password/", views.ChangePasswordView.as_view(), name="change-password"
    ),
    path(
        "forget_password/", views.ForgetPasswordView.as_view(), name="forget-password"
    ),
    path("reset_password/", views.ResetPasswordView.as_view(), name="reset-password"),
]
