"""Tests for the Django REST Framework browsable API."""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse

pytestmark = pytest.mark.django_db

User = get_user_model()

PASSWORD = "correct-horse-battery"
LISTS_URL = "/api/v1/lists/"


@pytest.fixture
def user():
    return User.objects.create_user(
        email="owner@example.com",
        password=PASSWORD,
    )


class TestBrowsableAPI:
    def test_anonymous_user_is_denied_access_to_lists(self, client):
        response = client.get(LISTS_URL)

        assert response.status_code in (302, 403, 401)

    def test_authenticated_user_receives_browsable_api(self, client, user):
        client.force_login(user)

        response = client.get(
            LISTS_URL,
            HTTP_ACCEPT="text/html",
        )

        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/html")
        assert b"BrowsableAPIRenderer" not in response.content

    def test_authenticated_user_can_request_json(self, client, user):
        client.force_login(user)

        response = client.get(
            LISTS_URL,
            HTTP_ACCEPT="application/json",
        )

        assert response.status_code == 200
        assert response["Content-Type"].startswith("application/json")
        assert response.json() == []


class TestBrowsableAPIAuthentication:
    def test_api_auth_login_page_is_available(self, client):
        response = client.get(reverse("rest_framework:login"))

        assert response.status_code == 200
        assert response["Content-Type"].startswith("text/html")

    def test_api_auth_login_authenticates_user(self, client, user):
        response = client.post(
            reverse("rest_framework:login"),
            {
                "username": user.email,
                "password": PASSWORD,
            },
        )

        assert response.status_code == 302
        assert "_auth_user_id" in client.session

    def test_api_auth_logout_ends_session(self, client, user):
        client.force_login(user)

        response = client.post(reverse("rest_framework:logout"))

        assert response.status_code == 200
        assert "_auth_user_id" not in client.session
