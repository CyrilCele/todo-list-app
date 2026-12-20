from allauth.account.models import EmailAddress
from django.contrib.auth import authenticate, get_user_model, login, logout
from django.core.exceptions import ImproperlyConfigured
from django.db import IntegrityError
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect, ensure_csrf_cookie
from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from .email import send_signup_verification
from .serializers import (
    LoginSerializer,
    RegisterSerializer,
    UserPreferencesSerializer,
    UserSerializer,
)

User = get_user_model()

DUPLICATE_EMAIL_MESSAGE = "An account with this email already exists."
UNKNOWN_EMAIL_MESSAGE = "No account exists with this email address."
INCORRECT_PASSWORD_MESSAGE = "Incorrect password. Please try again."


# DRF's SessionAuthentication only checks CSRF for requests that are already signed in,
# and APIView is csrf_exempt. Register and login are used while signed out, so they must
# opt in to Django's CSRF protection explicitly (section 6.3).
@method_decorator(csrf_protect, name="dispatch")
class RegisterView(APIView):
    """POST /api/v1/auth/register/ - create an account and send verification email."""

    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_register"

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

        send_signup_verification(request._request, user)
        return Response(
            {
                "message": (
                    "Account created. Check your email for a verification link "
                    "before signing in."
                )
            },
            status=status.HTTP_201_CREATED,
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    """POST /api/v1/auth/login/ - verify credentials and start a session."""

    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (ScopedRateThrottle,)
    throttle_scope = "auth_login"

    def post(self, request):
        serializer = LoginSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        # Email is already trimmed and lowercased by the serializer.
        email = serializer.validated_data["email"]
        if not User.objects.filter(email__iexact=email).exists():
            return Response(
                {"error": UNKNOWN_EMAIL_MESSAGE}, status=status.HTTP_401_UNAUTHORIZED
            )

        user = authenticate(
            request,
            email=email,
            password=serializer.validated_data["password"],
        )
        if user is None:
            return Response(
                {"error": INCORRECT_PASSWORD_MESSAGE},
                status=status.HTTP_401_UNAUTHORIZED,
            )

        if not EmailAddress.objects.filter(
            user=user,
            email__iexact=email,
            verified=True,
        ).exists():
            return Response(
                {
                    "error": (
                        "Please verify your email address before signing in. "
                        "Check your inbox for the confirmation link."
                    )
                },
                status=status.HTTP_403_FORBIDDEN,
            )

        login(
            request, user, backend="django.contrib.auth.backends.ModelBackend"
        )  # also rotates the session key and the CSRF token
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

    def get_permissions(self):
        if self.request.method == "PATCH":
            return [IsAuthenticated()]
        return [AllowAny()]

    def get(self, request):
        if request.user.is_authenticated:
            return Response(
                {
                    "authenticated": True,
                    "user": UserPreferencesSerializer(request.user).data,
                }
            )
        return Response({"authenticated": False})

    def patch(self, request):
        serializer = UserPreferencesSerializer(
            request.user,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            {
                "authenticated": True,
                "user": serializer.data,
            }
        )


class PushSubscriptionListView(APIView):
    """GET/POST /api/v1/auth/push-subscriptions/."""

    permission_classes = (IsAuthenticated,)

    def get(self, request):
        from .models import PushSubscription
        from .serializers import PushSubscriptionSerializer

        subscriptions = PushSubscription.objects.filter(user=request.user)
        serializer = PushSubscriptionSerializer(subscriptions, many=True)
        return Response(serializer.data)

    def post(self, request):
        from django.db import IntegrityError, transaction

        from .models import PushSubscription
        from .serializers import PushSubscriptionSerializer

        serializer = PushSubscriptionSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data

        try:
            with transaction.atomic():
                subscription, created = PushSubscription.objects.get_or_create(
                    endpoint=data["endpoint"],
                    defaults={
                        "user": request.user,
                        "p256dh": data["p256dh"],
                        "auth": data["auth"],
                        "user_agent": data.get("user_agent", ""),
                    },
                )

                if not created:
                    subscription = PushSubscription.objects.select_for_update().get(
                        pk=subscription.pk
                    )

                    if subscription.user_id != request.user.id:
                        return Response(
                            {"error": "This push endpoint belongs to another account."},
                            status=status.HTTP_409_CONFLICT,
                        )

                    subscription.p256dh = data["p256dh"]
                    subscription.auth = data["auth"]
                    subscription.user_agent = data.get("user_agent", "")
                    subscription.save(
                        update_fields=(
                            "p256dh",
                            "auth",
                            "user_agent",
                            "updated_at",
                        )
                    )

        except IntegrityError:
            return Response(
                {"error": "This push endpoint is already registered."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            PushSubscriptionSerializer(subscription).data,
            status=status.HTTP_201_CREATED if created else status.HTTP_200_OK,
        )


class PushSubscriptionDetailView(APIView):
    """DELETE /api/v1/auth/push-subscriptions/{pk}/."""

    permission_classes = (IsAuthenticated,)

    def delete(self, request, pk):
        from django.shortcuts import get_object_or_404

        from .models import PushSubscription

        subscription = get_object_or_404(
            PushSubscription,
            pk=pk,
            user=request.user,
        )
        subscription.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class PushPublicKeyView(APIView):
    """GET /api/v1/auth/push-public-key/ - expose the public VAPID key."""

    authentication_classes = ()
    permission_classes = (AllowAny,)

    def get(self, request):
        from apps.accounts.services.vapid import get_vapid_public_key

        try:
            public_key = get_vapid_public_key()
        except ImproperlyConfigured:
            return Response(
                {"error": "Push notifications are not configured."},
                status=status.HTTP_503_SERVICE_UNAVAILABLE,
            )

        return Response({"public_key": public_key})
