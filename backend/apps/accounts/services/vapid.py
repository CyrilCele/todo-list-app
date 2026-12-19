"""VAPID configuration and public-key utilities for Web Push."""

import base64
from functools import lru_cache

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from py_vapid import Vapid


@lru_cache(maxsize=1)
def _load_vapid():
    """Load and validate the configured VAPID private key."""
    private_key = settings.WEBPUSH_VAPID_PRIVATE_KEY

    if not private_key:
        raise ImproperlyConfigured("WEBPUSH_VAPID_PRIVATE_KEY is not configured.")

    try:
        vapid = Vapid.from_pem(private_key.encode("utf-8"))
        vapid.public_pem()
    except (TypeError, ValueError) as error:
        raise ImproperlyConfigured("WEBPUSH_VAPID_PRIVATE_KEY is invalid.") from error

    return vapid


def get_vapid_subject():
    """Return the configured VAPID contact identity."""
    subject = settings.WEBPUSH_VAPID_SUBJECT.strip()

    if not subject.startswith(("mailto:", "https://")):
        raise ImproperlyConfigured(
            "WEBPUSH_VAPID_SUBJECT must be a mailto: or HTTPS URI."
        )

    return subject


def get_vapid_public_key():
    """Return the browser-compatible Base64URL public key."""
    from cryptography.hazmat.primitives import serialization

    public_key = _load_vapid()._public_key

    raw_key = public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint,
    )

    return base64.urlsafe_b64encode(raw_key).rstrip(b"=").decode("ascii")


def get_vapid_private_key():
    """Return the validated VAPID key object for server-side delivery."""
    return _load_vapid()
