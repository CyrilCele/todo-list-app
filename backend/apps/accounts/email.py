"""Account email delivery helpers."""

from allauth.account.models import EmailAddress


def send_signup_verification(request, user):
    """Create the user's primary email record and send its confirmation message."""
    address, _ = EmailAddress.objects.get_or_create(
        user=user,
        email=user.email.lower(),
        defaults={"primary": True, "verified": False},
    )
    address.send_confirmation(request, signup=True)
    return address
