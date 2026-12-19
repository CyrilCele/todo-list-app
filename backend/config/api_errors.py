"""JSON error handling for the API (Appendix A: every error is {"error": "message"})."""

from django.http import JsonResponse
from rest_framework import status
from rest_framework.exceptions import (
    AuthenticationFailed,
    NotAuthenticated,
    PermissionDenied,
)
from rest_framework.views import exception_handler

CSRF_MESSAGE = "Your session expired. Please refresh the page and try again."
NOT_SIGNED_IN_MESSAGE = "You must be signed in."
INVALID_REQUEST_MESSAGE = "Invalid request."


def first_message(data):
    """Reduce a DRF error payload (dict, list or string) to one readable message."""
    while isinstance(data, dict | list | tuple):
        if not data:
            return INVALID_REQUEST_MESSAGE
        data = next(iter(data.values())) if isinstance(data, dict) else data[0]
    return str(data)


def api_exception_handler(exc, context):
    """DRF exception handler that always returns {"error": "..."}.

    - Not signed in -> 401 (DRF would otherwise answer 403 for session auth).
    - 403 is reserved for CSRF failures, per Appendix A.
    - Everything else keeps DRF's status code with the first message found.
    """
    response = exception_handler(exc, context)
    if response is None:
        return None  # unexpected error: Django's 500 handling takes over

    if isinstance(exc, NotAuthenticated | AuthenticationFailed):
        response.status_code = status.HTTP_401_UNAUTHORIZED
        message = NOT_SIGNED_IN_MESSAGE
    elif isinstance(exc, PermissionDenied) and str(exc.detail).startswith(
        "CSRF Failed:"
    ):
        message = CSRF_MESSAGE
    else:
        message = first_message(response.data)

    response.data = {"error": message}
    return response


def csrf_failure(request, reason=""):
    """Used as CSRF_FAILURE_VIEW so a rejected token returns JSON, not an HTML page."""
    return JsonResponse({"error": CSRF_MESSAGE}, status=status.HTTP_403_FORBIDDEN)
