from django.contrib.auth import authenticate, get_user_model, login, logout
from django.db import IntegrityError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from .serializers import LoginSerializer, RegisterSerializer, UserSerializer

User = get_user_model()

DUPLICATE_EMAIL_MESSAGE = "An account with this email already exists."
BAD_CREDENTIALS_MESSAGE = "Incorrect email or password."


# DRF's SessionAuthentication only checks CSRF for requests that are already signed in,
# and APIView is csrf_exempt. Register and login are used while signed out, so they must
# opt in to Django's CSRF protection explicitly (section 6.3).
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    """POST /api/v1/auth/register/ - create an account and sign the new user in."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]
        password = serializer.validated_data["password"]

        if User.objects.filter(email=email).exists():
            return Response(
                {"error": DUPLICATE_EMAIL_MESSAGE}, status=status.HTTP_409_CONFLICT
            )

        try:
            user = User.objects.create_user(email=email, password=password)
        except IntegrityError:  # two simultaneous registrations for the same email
            return Response(
                {"error": DUPLICATE_EMAIL_MESSAGE}, status=status.HTTP_409_CONFLICT
            )

        login(request, user)
        return Response(
            {"user": UserSerializer(user).data}, status=status.HTTP_201_CREATED
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """POST /api/v1/auth/login/ - verify credentials and start a session."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Email is already trimmed and lowercased by the serializer. authenticate()
        # also rejects inactive users. Unknown email and wrong password give the
        # same response so the API does not reveal which emails are registered.
        user = authenticate(
            request,
            email=serializer.validated_data["email"],
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"error": BAD_CREDENTIALS_MESSAGE}, status=status.HTTP_401_UNAUTHORIZED
            )

        login(request, user)  # also rotates the session key and the CSRF token
        return Response({"user": UserSerializer(user).data})


class LogoutView(APIView):
    """POST /api/v1/auth/logout/ - end the session. Signed-out callers get 401."""

    permission_classes = (IsAuthenticated,)

    def post(self, request):
        logout(request)
        return Response({"message": "Logged out."})


# ensure_csrf_cookie guarantees the browser has a csrftoken cookie after the first
# /api/v1/auth/me/ call, even if an HTML page forgot to render {% csrf_token %}.
@method_decorator(ensure_csrf_cookie, name="dispatch")
class MeView(APIView):
    """GET /api/v1/auth/me/ - lets the frontend ask "am I signed in?" (never returns 401)."""

    permission_classes = (AllowAny,)

    def get(self, request):
        if request.user.is_authenticated:
            return Response(
                {"authenticated": True, "user": UserSerializer(request.user).data}
            )
        return Response({"authenticated": False})
