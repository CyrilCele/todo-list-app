from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from rest_framework import serializers

from .validators import validate_non_disposable_email

User = get_user_model()

REQUIRED_MESSAGE = "Email and password are required."
INVALID_EMAIL_MESSAGE = "Please enter a valid email address."
SHORT_PASSWORD_MESSAGE = "Password must be at least 8 characters."

_REQUIRED = {
    "required": REQUIRED_MESSAGE,
    "blank": REQUIRED_MESSAGE,
    "null": REQUIRED_MESSAGE,
}


class UserSerializer(serializers.ModelSerializer):
    """The user shape the frontend receives: {"id": 1, "email": "..."}."""

    class Meta:
        model = User
        fields = ("id", "email")
        read_only_fields = fields


class RegisterSerializer(serializers.Serializer):
    email = serializers.EmailField(
        max_length=254,
        error_messages={
            **_REQUIRED,
            "invalid": INVALID_EMAIL_MESSAGE,
            "max_length": INVALID_EMAIL_MESSAGE,
        },
    )
    # Passwords are never trimmed: leading/trailing spaces are part of the password.
    password = serializers.CharField(
        trim_whitespace=False,
        min_length=8,
        error_messages={**_REQUIRED, "min_length": SHORT_PASSWORD_MESSAGE},
    )

    def validate_email(self, value):
        email = value.strip().lower()
        try:
            validate_non_disposable_email(email)
        except DjangoValidationError as error:
            raise serializers.ValidationError(error.messages) from error
        return email

    def validate(self, attrs):
        user = User(email=attrs["email"])
        try:
            validate_password(attrs["password"], user=user)
        except DjangoValidationError as error:
            raise serializers.ValidationError({"password": error.messages}) from error
        return attrs


class LoginSerializer(serializers.Serializer):
    # CharField, not EmailField: a malformed email is just "incorrect credentials" (401).
    email = serializers.CharField(error_messages=_REQUIRED)
    password = serializers.CharField(trim_whitespace=False, error_messages=_REQUIRED)

    def validate_email(self, value):
        return value.strip().lower()


class UserPreferencesSerializer(serializers.ModelSerializer):
    """Expose and validate the authenticated user's application preferences."""

    class Meta:
        model = User
        fields = (
            "id",
            "email",
            "first_name",
            "last_name",
            "theme",
            "accent_color",
            "push_notifications_enabled",
            "email_reminders_enabled",
        )
        read_only_fields = ("id", "email")


class PushSubscriptionSerializer(serializers.ModelSerializer):
    """Validate and expose a user's browser push subscription."""

    endpoint = serializers.URLField(
        max_length=2048,
        validators=[],
    )

    class Meta:
        from .models import PushSubscription

        model = PushSubscription
        fields = (
            "id",
            "endpoint",
            "p256dh",
            "auth",
            "user_agent",
            "created_at",
            "updated_at",
        )
        read_only_fields = ("id", "created_at", "updated_at")

    def validate_endpoint(self, value):
        from urllib.parse import urlsplit

        if urlsplit(value).scheme != "https":
            raise serializers.ValidationError(
                "Push subscription endpoints must use HTTPS."
            )
        return value
