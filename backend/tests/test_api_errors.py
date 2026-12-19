"""Tests for consistent API error responses."""

import json

import pytest
from config.api_errors import (
    INVALID_REQUEST_MESSAGE,
    NOT_SIGNED_IN_MESSAGE,
    api_exception_handler,
    csrf_failure,
)
from django.test import RequestFactory
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
    ValidationError,
)
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView


@pytest.fixture
def exception_context():
    """Provide the request and view context expected by DRF."""
    request = APIRequestFactory().get("/api/v1/restricted/")
    return {"request": request, "view": APIView()}


@pytest.mark.parametrize(
    "exception",
    [
        PermissionDenied("You do not have permission."),
        PermissionDenied("This action is not allowed."),
    ],
)
def test_permission_denied_is_not_reported_as_csrf_failure(
    exception_context, exception
):
    """Ordinary permission errors retain their message and 403 status."""
    response = api_exception_handler(exception, exception_context)

    assert response.status_code == 403
    assert response.data == {"error": str(exception.detail)}


@pytest.mark.parametrize(
    "exception",
    [
        NotAuthenticated("Authentication credentials were not provided."),
        AuthenticationFailed("Invalid authentication credentials."),
    ],
)
def test_authentication_errors_return_401(exception_context, exception):
    """Authentication failures consistently return the signed-out message."""
    response = api_exception_handler(exception, exception_context)

    assert response.status_code == 401
    assert response.data == {"error": NOT_SIGNED_IN_MESSAGE}


def test_validation_error_returns_first_message(exception_context):
    """Validation errors retain a readable first message."""
    exception = ValidationError(
        {"email": ["Enter a valid email address."], "password": ["Required."]}
    )

    response = api_exception_handler(exception, exception_context)

    assert response.status_code == 400
    assert response.data == {"error": "Enter a valid email address."}


def test_empty_validation_error_returns_generic_message(exception_context):
    """Empty error payloads use the documented fallback message."""
    exception = ValidationError({})

    response = api_exception_handler(exception, exception_context)

    assert response.status_code == 400
    assert response.data == {"error": INVALID_REQUEST_MESSAGE}


def test_csrf_failure_returns_json_403():
    """Django's CSRF failure view returns the documented JSON response."""
    request = RequestFactory().post("/api/v1/auth/logout/")

    response = csrf_failure(request, reason="CSRF token missing.")

    assert response.status_code == 403
    assert json.loads(response.content) == {
        "error": "Your session expired. Please refresh the page and try again."
    }


def test_drf_csrf_permission_denied_returns_standard_csrf_message(
    exception_context,
):
    """DRF session-authentication CSRF failures use the standard message."""
    exception = PermissionDenied("CSRF Failed: CSRF cookie not set.")

    response = api_exception_handler(exception, exception_context)

    assert response.status_code == 403
    assert response.data == {
        "error": "Your session expired. Please refresh the page and try again."
    }
