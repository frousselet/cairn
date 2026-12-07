# SPDX-License-Identifier: AGPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 François Rousselet
from django.urls import path

from accounts import views, views_passkey, views_sso
from accounts.sso import OIDC, SAML
from mcp.views import OAuthAppCreateView, OAuthAppDeleteView, OAuthAppListView

app_name = "accounts"

urlpatterns = [
    # Authentication
    path("login/", views.LoginView.as_view(), name="login"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("activate/<uidb64>/<token>/", views.UserActivateView.as_view(), name="activate"),

    # Single sign-on
    path("sso/oidc/login/", views_sso.SingleSignOnStartView.as_view(protocol=OIDC), name="sso-oidc-login"),
    path("sso/oidc/callback/", views_sso.OidcCallbackView.as_view(), name="sso-oidc-callback"),
    path("sso/saml/login/", views_sso.SingleSignOnStartView.as_view(protocol=SAML), name="sso-saml-login"),
    path("sso/saml/acs/", views_sso.SamlAssertionConsumerView.as_view(), name="sso-saml-acs"),
    path("sso/saml/metadata/", views_sso.SamlMetadataView.as_view(), name="sso-saml-metadata"),

    # Passkeys
    path("passkeys/register/begin/", views_passkey.PasskeyRegisterBeginView.as_view(), name="passkey-register-begin"),
    path("passkeys/register/complete/", views_passkey.PasskeyRegisterCompleteView.as_view(), name="passkey-register-complete"),
    path("passkeys/login/begin/", views_passkey.PasskeyLoginBeginView.as_view(), name="passkey-login-begin"),
    path("passkeys/login/complete/", views_passkey.PasskeyLoginCompleteView.as_view(), name="passkey-login-complete"),
    path("passkeys/<uuid:pk>/delete/", views_passkey.PasskeyDeleteView.as_view(), name="passkey-delete"),
    path("passkeys/", views_passkey.PasskeyListView.as_view(), name="passkey-list"),

    # Profile
    path("profile/", views.ProfileView.as_view(), name="profile"),
    path("profile/reset-helpers/", views.ResetHelpersView.as_view(), name="reset-helpers"),
    path("password/change/", views.PasswordChangeView.as_view(), name="password-change"),

    # Company settings
    path("company/", views.CompanySettingsView.as_view(), name="company-settings"),

    # Users
    path("users/", views.UserListView.as_view(), name="user-list"),
    path("users/table-body/", views.UserTableBodyView.as_view(), name="user-table-body"),
    path("users/create/", views.UserCreateView.as_view(), name="user-create"),
    path("users/<uuid:pk>/", views.UserDetailView.as_view(), name="user-detail"),
    path("users/<uuid:pk>/edit/", views.UserUpdateView.as_view(), name="user-update"),

    # Groups
    path("groups/", views.GroupListView.as_view(), name="group-list"),
    path("groups/table-body/", views.GroupTableBodyView.as_view(), name="group-table-body"),
    path("groups/create/", views.GroupCreateView.as_view(), name="group-create"),
    path("groups/<uuid:pk>/", views.GroupDetailView.as_view(), name="group-detail"),
    path("groups/<uuid:pk>/edit/", views.GroupUpdateView.as_view(), name="group-update"),
    path("groups/<uuid:pk>/delete/", views.GroupDeleteView.as_view(), name="group-delete"),
    path("groups/<uuid:pk>/permissions/", views.GroupPermissionsUpdateView.as_view(), name="group-permissions-update"),
    path("groups/<uuid:pk>/users/", views.GroupUsersUpdateView.as_view(), name="group-users-update"),
    path("groups/<uuid:pk>/scopes/", views.GroupScopesUpdateView.as_view(), name="group-scopes-update"),

    # Impersonation
    path("impersonate/<uuid:pk>/start/", views.ImpersonateStartView.as_view(), name="impersonate-start"),
    path("impersonate/stop/", views.ImpersonateStopView.as_view(), name="impersonate-stop"),

    # Permissions
    path("permissions/", views.PermissionListView.as_view(), name="permission-list"),
    path("permissions/table-body/", views.PermissionTableBodyView.as_view(), name="permission-table-body"),

    # Logs
    path("access-logs/", views.AccessLogListView.as_view(), name="access-log-list"),
    path("access-logs/table-body/", views.AccessLogTableBodyView.as_view(), name="access-log-table-body"),
    path("action-logs/", views.ActionLogListView.as_view(), name="action-log-list"),

    # Calendar subscriptions
    path("calendar-subscriptions/", views.CalendarSubscriptionListView.as_view(), name="calendar-subscription-list"),
    path("calendar-subscriptions/table-body/", views.CalendarSubscriptionTableBodyView.as_view(), name="calendar-subscription-table-body"),
    path("calendar-subscriptions/<uuid:pk>/revoke/", views.CalendarSubscriptionRevokeView.as_view(), name="calendar-subscription-revoke"),

    # OAuth credentials (MCP)
    path("oauth-apps/create/", OAuthAppCreateView.as_view(), name="oauth-app-create"),
    path("oauth-apps/<uuid:pk>/delete/", OAuthAppDeleteView.as_view(), name="oauth-app-delete"),
    path("oauth-apps/", OAuthAppListView.as_view(), name="oauth-app-list"),
]
