import os

from .base import *

# Keep console email for ordinary local development. Set EMAIL_HOST in .env
# to deliver verification and password-reset messages through a real SMTP service.
if os.environ.get("EMAIL_HOST"):
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_HOST = os.environ["EMAIL_HOST"]
    EMAIL_PORT = int(os.environ.get("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.environ.get("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.environ.get("EMAIL_HOST_PASSWORD", "")
    EMAIL_USE_TLS = os.environ.get("EMAIL_USE_TLS", "True").lower() == "true"
    EMAIL_USE_SSL = os.environ.get("EMAIL_USE_SSL", "False").lower() == "true"

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Secure cookies are not sent over plain http://localhost, so login would silently fail.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
