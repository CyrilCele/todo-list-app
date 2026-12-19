import pytest
from django.contrib.auth import get_user_model
from rest_framework.test import APIClient

pytestmark = pytest.mark.django_db

User = get_user_model()

REGISTER_URL = "/api/v1/auth/register/"
LOGIN_URL = "/api/v1/auth/login/"
LOGOUT_URL = "/api/v1/auth/logout/"
ME_URL = "/api/v1/auth/me/"

EMAIL = "zee@example.com"
PASSWORD = "correct-horse-battery"

REQUIRED = "Email and password are required."
INVALID_EMAIL = "Please enter a valid email address."
SHORT_PASSWORD = "Password must be at least 8 characters."
DUPLICATE = "An account with this email already exists."
BAD_CREDENTIALS = "Incorrect email or password."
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
    return User.objects.create_user(email=EMAIL, password=PASSWORD)


def csrf_headers(client):
    """Header a browser would send, using the csrftoken cookie the server set."""
    if "csrftoken" not in client.cookies:
        client.get(ME_URL)  # The endpoint sets the csrftoken cookie
    return {"HTTP_X_CSRFTOKEN": client.cookies["csrftoken"].value}


class TestRegistration:
    def test_register_creates_user_and_signs_them_in(self, api_client):
        response = api_client.post(
            REGISTER_URL,
            {"email": "  Zee@Example.COM ", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 201
        user = User.objects.get()
        assert user.email == EMAIL
        assert response.json() == {"user": {"id": user.id, "email": EMAIL}}
        # Signed in straight away (AUTH-01 / AUTH-04)
        assert api_client.get(ME_URL).json()["authenticated"] is True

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

    def test_email_matching_is_case_insensitive(self, api_client, user):
        response = api_client.post(
            LOGIN_URL,
            {"email": " ZEE@Example.com ", "password": PASSWORD},
            format="json",
        )

        assert response.status_code == 200

    @pytest.mark.parametrize(
        "payload",
        [
            {"email": EMAIL, "password": "wrong-password"},
            {"email": "nobody@example.com", "password": PASSWORD},
            {"email": "not-an-email", "password": PASSWORD},
        ],
    )
    def test_bad_credentials_return_the_same_401(self, api_client, user, payload):
        response = api_client.post(LOGIN_URL, payload, format="json")

        assert response.status_code == 401
        assert response.json() == {"error": BAD_CREDENTIALS}
        assert api_client.get(ME_URL).json() == {"authenticated": False}

    @pytest.mark.parametrize(
        "payload",
        [{}, {"email": EMAIL}, {"password": PASSWORD}, {"email": "", "password": ""}],
    )
    def test_missing_fields_return_400(self, api_client, payload):
        response = api_client.post(LOGIN_URL, payload, format="json")

        assert response.status_code == 400
        assert response.json() == {"error": REQUIRED}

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
            "user": {"id": user.id, "email": EMAIL},
        }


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
        """Register -> logout -> login, reading the cookie fresh each time like client.js."""
        payload = {"email": EMAIL, "password": PASSWORD}

        register = csrf_client.post(
            REGISTER_URL, payload, format="json", **csrf_headers(csrf_client)
        )
        assert register.status_code == 201

        logout = csrf_client.post(LOGOUT_URL, **csrf_headers(csrf_client))
        assert logout.status_code == 200

        login = csrf_client.post(
            LOGIN_URL, payload, format="json", **csrf_headers(csrf_client)
        )
        assert login.status_code == 200
        assert csrf_client.get(ME_URL).json()["authenticated"] is True
