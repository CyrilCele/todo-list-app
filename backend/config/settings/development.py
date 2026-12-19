from .base import *

DEBUG = True
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]

# Secure cookies are not sent over plain http://localhost, so login would silently fail.
SESSION_COOKIE_SECURE = False
CSRF_COOKIE_SECURE = False
