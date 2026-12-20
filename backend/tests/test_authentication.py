import pytest
from allauth.account.models import EmailAddress
from django.contrib.auth import get_user_model
from django.core import mail
from django.core.cache import cache
from django.test import override_settings
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def clear_throttle_cache():
    cache.clear()
    yield
    cache.clear()


User = get_user_model()

REGISTER_URL = "/api/v1/auth/register/"
LOGIN_URL = "/api/v1/auth/login/"
LOGOUT_URL = "/api/v1/auth/logout/"
ME_URL = "/api/v1/auth/me/"
PUSH_SUBSCRIPTIONS_URL = "/api/v1/auth/push-subscriptions/"

EMAIL = "zee@example.com"
PASSWORD = "Correct-Horse-42!"

REQUIRED = "Email and password are required."
INVALID_EMAIL = "Please enter a valid email address."
SHORT_PASSWORD = "Password must be at least 8 characters."
DUPLICATE = "An account with this email already exists."
UNKNOWN_EMAIL = "No account exists with this email address."
INCORRECT_PASSWORD = "Incorrect password. Please try again."
CSRF_ERROR = "Your session expired. Please refresh the page and try again."


@pytest.fixture
def api_client():
    return APIClient()


@pytest.fixture
def csrf_client():
    """A client that enforces CSRF checks, like a real browser."""
    return APIClient(enforce_csrf_checks=True)


@pytest.fixture
def user():
    user = User.objects.create_user(email=EMAIL, password=PASSWORD)
    EmailAddress.objects.create(user=user, email=EMAIL, primary=True, verified=True)
    return user


def csrf_headers(client):
    """Header a browser would send, using the csrftoken cookie the server set."""
    if "csrftoken" not in client.cookies:
        client.get(ME_URL)  # The endpoint sets the csrftoken cookie
    return {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}


class TestRegistration:
    @override_settings(EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend")
    def test_register_creates_unverified_user_without_signing_them_in(self, api_client):
        response = api_client.post(
            REGISTER_URL,
            {"email": "  Zee@Example.COM ", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 201
        user = User.objects.get()
        assert user.email == EMAIL
        assert response.json() == {
            "message": (
                "Account created. Check your email for a verification link "
                "before signing in."
            )
        }
        address = EmailAddress.objects.get(user=user)
        assert address.email == EMAIL
        assert address.verified is False
        assert len(mail.outbox) == 1
        assert EMAIL in mail.outbox[0].to
        assert "confirm" in mail.outbox[0].subject.lower()
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    def test_password_is_hashed(self, api_client):
        api_client.post(
            REGISTER_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        user = User.objects.get()
        assert user.password != PASSWORD
        assert user.check_password(PASSWORD)

    def test_duplicate_email_is_rejected_case_insensitively(self, api_client, user):
        response = api_client.post(
            REGISTER_URL,
            {"email": "ZEE@example.com", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 409
        assert response.json() == {"error": DUPLICATE}
        assert User.objects.count() == 1

    @pytest.mark.parametrize(
        ("payload", "message"),
        [
            ({"email": "not-an-email", "password": PASSWORD}, INVALID_EMAIL),
            ({"email": "zee@", "password": PASSWORD}, INVALID_EMAIL),
            ({"email": EMAIL, "password": "short"}, SHORT_PASSWORD),
            ({"email": "", "password": PASSWORD}, REQUIRED),
            ({"email": EMAIL, "password": ""}, REQUIRED),
            ({"password": PASSWORD}, REQUIRED),
            ({"email": EMAIL}, REQUIRED),
            ({}, REQUIRED),
        ],
    )
    def test_invalid_input_returns_400_with_clear_message(
        self, api_client, payload, message
    ):
        response = api_client.post(REGISTER_URL, payload, format="json")

        assert response.status_code == 400
        assert response.json() == {"error": message}
        assert User.objects.count() == 0

    @pytest.mark.parametrize(
        "password",
        [
            "password",
            "12345678",
            "zee@example.com",
            "lowercase-only",
            "UPPERCASE-ONLY",
            "No-Digits!",
            "NoSpecial123",
        ],
    )
    def test_configured_password_validators_reject_weak_passwords(
        self, api_client, password
    ):
        response = api_client.post(
            REGISTER_URL,
            {"email": EMAIL, "password": password},
            format="json",
        )

        assert response.status_code == 400
        assert set(response.json()) == {"error"}
        assert User.objects.count() == 0

    def test_malformed_json_returns_json_error(self, api_client):
        response = api_client.post(
            REGISTER_URL, data="{bad", content_type="application/json"
        )

        assert response.status_code == 400
        assert set(response.json()) == {"error"}


class TestLogin:
    def test_login_succeeds_and_session_persists(self, api_client, user):
        response = api_client.post(
            LOGIN_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        assert response.status_code == 200
        assert response.json() == {"user": {"id": user.id, "email": EMAIL}}
        # Same client = same session cookie, like a page refresh (AUTH-04)
        for _ in range(2):
            assert api_client.get(ME_URL).json()["authenticated"] is True

    def test_unverified_email_cannot_sign_in(self, api_client):
        User.objects.create_user(email=EMAIL, password=PASSWORD)

        response = api_client.post(
            LOGIN_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        assert response.status_code == 403
        assert "verify your email address" in response.json()["error"].lower()
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    def test_email_matching_is_case_insensitive(self, api_client, user):
        response = api_client.post(
            LOGIN_URL,
            {"email": " ZEE@Example.com ", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 200

    def test_unknown_email_returns_account_not_found(self, api_client):
        response = api_client.post(
            LOGIN_URL,
            {"email": "nobody@example.com", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 401
        assert response.json() == {"error": UNKNOWN_EMAIL}
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    @pytest.mark.parametrize(
        "payload",
        [
            {"email": EMAIL, "password": "wrong-password"},
        ],
    )
    def test_existing_email_with_invalid_credentials_returns_password_error(
        self, api_client, user, payload
    ):
        response = api_client.post(LOGIN_URL, payload, format="json")

        assert response.status_code == 401
        assert response.json() == {"error": INCORRECT_PASSWORD}
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    @pytest.mark.parametrize(
        "payload",
        [{}, {"email": EMAIL}, {"password": PASSWORD}, {"email": "", "password": ""}],
    )
    def test_missing_fields_return_400(self, api_client, payload):
        response = api_client.post(LOGIN_URL, payload, format="json")

        assert response.status_code == 400
        assert response.json() == {"error": REQUIRED}

    def test_login_is_rate_limited(self, api_client, user):
        payload = {"email": EMAIL, "password": "wrong-password"}

        for _ in range(10):
            response = api_client.post(LOGIN_URL, payload, format="json")
            assert response.status_code == 401

        limited = api_client.post(LOGIN_URL, payload, format="json")

        assert limited.status_code == 429
        assert set(limited.json()) == {"error"}

    def test_registration_is_rate_limited(self, api_client):
        for number in range(5):
            response = api_client.post(
                REGISTER_URL,
                {
                    "email": f"registration-{number}@example.com",
                    "password": PASSWORD,
                },
                format="json",
            )
            assert response.status_code == 201

        limited = api_client.post(
            REGISTER_URL,
            {"email": "sixth@example.com", "password": PASSWORD},
            format="json",
        )

        assert limited.status_code == 429
        assert set(limited.json()) == {"error"}
        assert User.objects.count() == 5

    def test_inactive_user_cannot_log_in(self, api_client, user):
        user.is_active = False
        user.save()

        response = api_client.post(
            LOGIN_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        assert response.status_code == 401


class TestLogout:
    def test_logout_ends_the_session(self, api_client, user):
        api_client.force_login(user)

        response = api_client.post(LOGOUT_URL)

        assert response.status_code == 200
        assert response.json() == {"message": "Logged out."}
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    def test_logout_when_signed_out_returns_401(self, api_client):
        response = api_client.post(LOGOUT_URL)

        assert response.status_code == 401
        assert set(response.json()) == {"error"}


class TestMe:
    def test_signed_out(self, api_client):
        response = api_client.get(ME_URL)

        assert response.status_code == 200
        assert response.json() == {"authenticated": False}

    def test_signed_in(self, api_client, user):
        api_client.force_login(user)

        response = api_client.get(ME_URL)

        assert response.status_code == 200
        assert response.json() == {
            "authenticated": True,
            "user": {
                "id": user.id,
                "email": EMAIL,
                "first_name": user.first_name,
                "last_name": user.last_name,
                "theme": "light",
                "accent_color": "#0284c7",
                "push_notifications_enabled": False,
                "email_reminders_enabled": True,
            },
        }

    def test_patch_updates_and_persists_all_preferences(self, api_client, user):
        api_client.force_login(user)
        payload = {
            "theme": "dark",
            "accent_color": "#7c3aed",
            "push_notifications_enabled": True,
            "email_reminders_enabled": False,
        }

        response = api_client.patch(ME_URL, payload, format="json")

        assert response.status_code == 200
        assert response.json()["user"] == {
            "id": user.id,
            "email": EMAIL,
            "first_name": user.first_name,
            "last_name": user.last_name,
            **payload,
        }

        user.refresh_from_db()
        assert user.theme == "dark"
        assert user.accent_color == "#7c3aed"
        assert user.push_notifications_enabled is True
        assert user.email_reminders_enabled is False

        refreshed = api_client.get(ME_URL)
        assert refreshed.status_code == 200
        assert refreshed.json()["user"] == response.json()["user"]

    def test_patch_updates_and_persists_profile_names(self, api_client, user):
        api_client.force_login(user)

        response = api_client.patch(
            ME_URL,
            {"first_name": "  Jordan  ", "last_name": "  Lee  "},
            format="json",
        )

        assert response.status_code == 200
        assert response.json()["user"]["first_name"] == "Jordan"
        assert response.json()["user"]["last_name"] == "Lee"
        assert response.json()["user"]["email"] == EMAIL

        user.refresh_from_db()
        assert user.first_name == "Jordan"
        assert user.last_name == "Lee"
        assert user.email == EMAIL

    def test_patch_rejects_overlong_profile_names(self, api_client, user):
        user.first_name = "Alex"
        user.last_name = "Morgan"
        user.save(update_fields=["first_name", "last_name"])
        api_client.force_login(user)

        response = api_client.patch(
            ME_URL,
            {"first_name": "A" * 151},
            format="json",
        )

        assert response.status_code == 400
        user.refresh_from_db()
        assert user.first_name == "Alex"
        assert user.last_name == "Morgan"

    @pytest.mark.parametrize(
        "payload",
        [
            {"theme": "blue"},
            {"accent_color": "not-a-colour"},
            {"accent_color": "#12345"},
            {"accent_color": "#12345678"},
        ],
    )
    def test_patch_rejects_invalid_preferences(self, api_client, user, payload):
        api_client.force_login(user)

        response = api_client.patch(ME_URL, payload, format="json")

        assert response.status_code == 400

        user.refresh_from_db()
        assert user.theme == "light"
        assert user.accent_color == "#0284c7"

    def test_patch_requires_authentication(self, api_client):
        response = api_client.patch(
            ME_URL,
            {"theme": "dark"},
            format="json",
        )

        assert response.status_code in (401, 403)
        assert (
            User.objects.get_or_create(email="unauthenticated@example.com")[0].theme
            == "light"
        )


class TestCsrf:
    """CSRF protection is enforced, never bypassed (README section 12)."""

    def test_register_without_token_is_rejected(self, csrf_client):
        response = csrf_client.post(
            REGISTER_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        assert response.status_code == 403
        assert response.json() == {"error": CSRF_ERROR}
        assert User.objects.count() == 0

    def test_login_without_token_is_rejected(self, csrf_client, user):
        response = csrf_client.post(
            LOGIN_URL, {"email": EMAIL, "password": PASSWORD}, format="json"
        )

        assert response.status_code == 403
        assert response.json() == {"error": CSRF_ERROR}

    def test_logout_without_token_is_rejected_and_keeps_session(
        self, csrf_client, user
    ):
        csrf_client.force_login(user)

        response = csrf_client.post(LOGOUT_URL)

        assert response.status_code == 403
        assert response.json() == {"error": CSRF_ERROR}
        assert csrf_client.get(ME_URL).json()["authenticated"] is True

    def test_invalid_token_is_rejected(self, csrf_client):
        response = csrf_client.post(
            REGISTER_URL,
            {"email": EMAIL, "password": PASSWORD},
            format="json",
            HTTP_X_CSRFTOKEN="not-the-real-token",
        )

        assert response.status_code == 403

    def test_full_flow_with_valid_tokens(self, csrf_client):
        """Register, verify, log in, log out, and log in again with fresh CSRF tokens."""
        payload = {"email": EMAIL, "password": PASSWORD}

        register = csrf_client.post(
            REGISTER_URL, payload, format="json", **csrf_headers(csrf_client)
        )
        assert register.status_code == 201

        registered_user = User.objects.get(email=EMAIL)
        EmailAddress.objects.filter(user=registered_user).update(verified=True)

        first_login = csrf_client.post(
            LOGIN_URL, payload, format="json", **csrf_headers(csrf_client)
        )
        assert first_login.status_code == 200
        assert csrf_client.get(ME_URL).json()["authenticated"] is True

        logout = csrf_client.post(LOGOUT_URL, **csrf_headers(csrf_client))
        assert logout.status_code == 200

        login = csrf_client.post(
            LOGIN_URL, payload, format="json", **csrf_headers(csrf_client)
        )
        assert login.status_code == 200
        assert csrf_client.get(ME_URL).json()["authenticated"] is True


class TestPushSubscriptions:
    def test_authenticated_user_can_register_subscription(self, api_client, user):
        api_client.force_login(user)
        payload = {
            "endpoint": "https://push.example.com/subscription/123",
            "p256dh": "test-public-key",
            "auth": "test-auth-secret",
            "user_agent": "Test Browser",
        }

        response = api_client.post(PUSH_SUBSCRIPTIONS_URL, payload, format="json")

        assert response.status_code == 201
        assert response.json()["endpoint"] == payload["endpoint"]
        assert response.json()["user_agent"] == "Test Browser"
        assert user.push_subscriptions.count() == 1

    def test_user_can_list_only_their_own_subscriptions(self, api_client, user):
        from apps.accounts.models import PushSubscription

        another_user = User.objects.create_user(
            email="another@example.com",
            password=PASSWORD,
        )
        PushSubscription.objects.create(
            user=user,
            endpoint="https://push.example.com/first",
            p256dh="first-key",
            auth="first-auth",
        )
        PushSubscription.objects.create(
            user=another_user,
            endpoint="https://push.example.com/second",
            p256dh="second-key",
            auth="second-auth",
        )
        api_client.force_login(user)

        response = api_client.get(PUSH_SUBSCRIPTIONS_URL)

        assert response.status_code == 200
        assert len(response.json()) == 1
        assert response.json()[0]["endpoint"] == ("https://push.example.com/first")

    def test_registering_existing_owned_endpoint_updates_keys(self, api_client, user):
        api_client.force_login(user)
        endpoint = "https://push.example.com/subscription/123"
        original = {
            "endpoint": endpoint,
            "p256dh": "old-key",
            "auth": "old-auth",
        }
        api_client.post(PUSH_SUBSCRIPTIONS_URL, original, format="json")

        updated = {
            "endpoint": endpoint,
            "p256dh": "new-key",
            "auth": "new-auth",
            "user_agent": "Updated Browser",
        }
        response = api_client.post(PUSH_SUBSCRIPTIONS_URL, updated, format="json")

        assert response.status_code == 200
        assert response.json()["p256dh"] == "new-key"
        assert response.json()["auth"] == "new-auth"
        assert response.json()["user_agent"] == "Updated Browser"
        assert user.push_subscriptions.count() == 1

    def test_another_user_cannot_claim_existing_endpoint(self, api_client, user):
        another_user = User.objects.create_user(
            email="another@example.com",
            password=PASSWORD,
        )
        api_client.force_login(user)
        payload = {
            "endpoint": "https://push.example.com/shared",
            "p256dh": "first-key",
            "auth": "first-auth",
        }
        assert (
            api_client.post(PUSH_SUBSCRIPTIONS_URL, payload, format="json").status_code
            == 201
        )

        api_client.force_login(another_user)
        response = api_client.post(
            PUSH_SUBSCRIPTIONS_URL,
            {
                **payload,
                "p256dh": "attempted-key",
            },
            format="json",
        )

        assert response.status_code == 409
        assert user.push_subscriptions.count() == 1
        assert another_user.push_subscriptions.count() == 0

    def test_user_can_delete_their_own_subscription(self, api_client, user):
        api_client.force_login(user)
        payload = {
            "endpoint": "https://push.example.com/delete-me",
            "p256dh": "test-key",
            "auth": "test-auth",
        }
        created = api_client.post(PUSH_SUBSCRIPTIONS_URL, payload, format="json")
        subscription_id = created.json()["id"]

        response = api_client.delete(f"{PUSH_SUBSCRIPTIONS_URL}{subscription_id}/")

        assert response.status_code == 204
        assert user.push_subscriptions.count() == 0

    def test_user_cannot_delete_another_users_subscription(self, api_client, user):
        from apps.accounts.models import PushSubscription

        another_user = User.objects.create_user(
            email="another@example.com",
            password=PASSWORD,
        )
        subscription = PushSubscription.objects.create(
            user=another_user,
            endpoint="https://push.example.com/protected",
            p256dh="test-key",
            auth="test-auth",
        )
        api_client.force_login(user)

        response = api_client.delete(f"{PUSH_SUBSCRIPTIONS_URL}{subscription.id}/")

        assert response.status_code == 404
        assert PushSubscription.objects.filter(pk=subscription.pk).exists()

    def test_non_https_endpoint_is_rejected(self, api_client, user):
        api_client.force_login(user)
        response = api_client.post(
            PUSH_SUBSCRIPTIONS_URL,
            {
                "endpoint": "http://push.example.com/insecure",
                "p256dh": "test-key",
                "auth": "test-auth",
            },
            format="json",
        )

        assert response.status_code == 400
        assert user.push_subscriptions.count() == 0

    def test_missing_subscription_keys_are_rejected(self, api_client, user):
        api_client.force_login(user)
        response = api_client.post(
            PUSH_SUBSCRIPTIONS_URL,
            {"endpoint": "https://push.example.com/incomplete"},
            format="json",
        )

        assert response.status_code == 400
        assert user.push_subscriptions.count() == 0

    @pytest.mark.parametrize(
        ("method", "url", "payload"),
        [
            ("get", PUSH_SUBSCRIPTIONS_URL, None),
            (
                "post",
                PUSH_SUBSCRIPTIONS_URL,
                {
                    "endpoint": "https://push.example.com/anonymous",
                    "p256dh": "test-key",
                    "auth": "test-auth",
                },
            ),
            ("delete", f"{PUSH_SUBSCRIPTIONS_URL}1/", None),
        ],
    )
    def test_unauthenticated_requests_are_rejected(
        self, api_client, method, url, payload
    ):
        response = (
            getattr(api_client, method)(
                url,
                payload,
                format="json",
            )
            if payload is not None
            else getattr(api_client, method)(url)
        )

        assert response.status_code == 401

    def test_registration_requires_csrf_token(self, csrf_client, user):
        csrf_client.force_login(user)
        response = csrf_client.post(
            PUSH_SUBSCRIPTIONS_URL,
            {
                "endpoint": "https://push.example.com/csrf",
                "p256dh": "test-key",
                "auth": "test-auth",
            },
            format="json",
        )

        assert response.status_code == 403
        assert user.push_subscriptions.count() == 0


class TestPushPublicKey:
    def test_public_key_is_available_without_authentication(self, api_client, settings):
        import base64

        from cryptography.hazmat.primitives import serialization
        from py_vapid import Vapid

        vapid = Vapid()
        vapid.generate_keys()

        settings.WEBPUSH_VAPID_PRIVATE_KEY = vapid.private_pem().decode()
        settings.WEBPUSH_VAPID_SUBJECT = "mailto:test@example.com"

        from apps.accounts.services.vapid import _load_vapid

        _load_vapid.cache_clear()

        try:
            response = api_client.get("/api/v1/auth/push-public-key/")
        finally:
            _load_vapid.cache_clear()

        assert response.status_code == 200

        public_key = base64.urlsafe_b64decode(response.data["public_key"] + "=")
        expected_key = vapid._public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )

        assert public_key == expected_key
        assert len(public_key) == 65
        assert "private_key" not in response.data
        assert "private_pem" not in response.data

    def test_missing_private_key_returns_service_unavailable(
        self, api_client, settings
    ):
        from apps.accounts.services.vapid import _load_vapid

        settings.WEBPUSH_VAPID_PRIVATE_KEY = ""
        _load_vapid.cache_clear()

        try:
            response = api_client.get("/api/v1/auth/push-public-key/")
        finally:
            _load_vapid.cache_clear()

        assert response.status_code == 503
        assert response.data == {"error": "Push notifications are not configured."}

    def test_invalid_private_key_returns_service_unavailable(
        self, api_client, settings
    ):
        from apps.accounts.services.vapid import _load_vapid

        settings.WEBPUSH_VAPID_PRIVATE_KEY = "not-a-valid-key"
        _load_vapid.cache_clear()

        try:
            response = api_client.get("/api/v1/auth/push-public-key/")
        finally:
            _load_vapid.cache_clear()

        assert response.status_code == 503
