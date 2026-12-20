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
