"""Serve the Web Push service worker from the site root."""

from pathlib import Path

from django.http import HttpResponse


def service_worker(request):
    """Return the worker with permission to control the site root."""
    worker_path = Path(__file__).resolve().parents[2] / "static" / "service-worker.js"
    response = HttpResponse(
        worker_path.read_text(encoding="utf-8"),
        content_type="application/javascript; charset=utf-8",
    )
    response["Service-Worker-Allowed"] = "/"
    response["Cache-Control"] = "no-cache"
    return response
