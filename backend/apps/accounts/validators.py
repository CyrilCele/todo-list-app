"""Lightweight checks for commonly used disposable email domains."""

from django.core.exceptions import ValidationError

DISPOSABLE_EMAIL_DOMAINS = frozenset(
    {
        "10minutemail.com",
        "dispostable.com",
        "fakeinbox.com",
        "getnada.com",
        "guerrillamail.com",
        "mailinator.com",
        "maildrop.cc",
        "tempmail.com",
        "temp-mail.org",
        "throwawaymail.com",
        "yopmail.com",
    }
)


def validate_non_disposable_email(value):
    """Reject known disposable domains; email verification remains authoritative."""
    domain = value.rsplit("@", 1)[-1].strip().lower()
    if any(
        domain == blocked or domain.endswith(f".{blocked}")
        for blocked in DISPOSABLE_EMAIL_DOMAINS
    ):
        raise ValidationError(
            "Please use a permanent email address so you can verify your account "
            "and recover your password."
        )


class PasswordComplexityValidator:
    """Require mixed-case letters, a digit, and a non-alphanumeric symbol."""

    def validate(self, password, user=None):
        requirements = (
            (any(char.isupper() for char in password), "an uppercase letter"),
            (any(char.islower() for char in password), "a lowercase letter"),
            (any(char.isdigit() for char in password), "a number"),
            (
                any(not char.isalnum() and not char.isspace() for char in password),
                "a special character",
            ),
        )
        missing = [label for valid, label in requirements if not valid]

        if missing:
            from django.core.exceptions import ValidationError

            raise ValidationError(
                "Password must contain " + ", ".join(missing) + ".",
                code="password_complexity",
            )

    def get_help_text(self):
        return (
            "Your password must contain at least 8 characters, "
            "an uppercase letter, a lowercase letter, a number, "
            "and a special character."
        )
