from django.contrib.auth import get_user_model
from rest_framework import serializers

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
        return value.strip().lower()


class LoginSerializer(serializers.Serializer):
    # CharField, not EmailField: a malformed email is just "incorrect credentials" (401).
    email = serializers.CharField(error_messages=_REQUIRED)
    password = serializers.CharField(trim_whitespace=False, error_messages=_REQUIRED)

    def validate_email(self, value):
        return value.strip().lower()
