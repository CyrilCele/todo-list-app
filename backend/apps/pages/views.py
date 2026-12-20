"""Views for server-rendered application pages."""

import hashlib

from allauth.account.models import EmailAddress
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import get_user_model, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.mixins import LoginRequiredMixin
from django.core.cache import cache
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST
from django.views.generic import TemplateView

from apps.accounts.email import send_signup_verification
from apps.tasks.models import Task
from apps.todo_lists.models import ToDoList

from .forms import LoginForm, RegistrationForm


class HomeView(TemplateView):
    """Display the public landing page to signed-out visitors."""

    template_name = "pages/home.html"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            return redirect("dashboard")
        return super().dispatch(request, *args, **kwargs)


class DashboardView(LoginRequiredMixin, TemplateView):
    """Display the authenticated user's task dashboard."""

    template_name = "app/dashboard.html"
    login_url = "login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        user = self.request.user

        lists = ToDoList.objects.filter(user=user).annotate(
            total_tasks=Count("tasks"),
            completed_tasks=Count(
                "tasks",
                filter=Q(tasks__is_completed=True),
            ),
        )

        task_counts = Task.objects.filter(todo_list__user=user).aggregate(
            total=Count("id"),
            completed=Count("id", filter=Q(is_completed=True)),
        )

        total_tasks = task_counts["total"]
        completed_tasks = task_counts["completed"]
        open_tasks = total_tasks - completed_tasks

        context.update(
            {
                "display_name": user.first_name or user.email.split("@")[0],
                "today": timezone.localdate(),
                "lists": lists,
                "total_tasks": total_tasks,
                "completed_tasks": completed_tasks,
                "open_tasks": open_tasks,
                "progress_percent": (
                    round(completed_tasks / total_tasks * 100) if total_tasks else 0
                ),
                "up_next": (
                    Task.objects.filter(
                        todo_list__user=user,
                        is_completed=False,
                    )
                    .select_related("todo_list")
                    .order_by("-priority", "-created_at", "id")[:5]
                ),
                "recently_completed": (
                    Task.objects.filter(
                        todo_list__user=user,
                        is_completed=True,
                    )
                    .select_related("todo_list")
                    .order_by("-created_at", "id")[:5]
                ),
            }
        )

        return context


def resend_verification_page(request):
    """Resend email verification without revealing whether an account exists."""

    if request.user.is_authenticated:
        return redirect("dashboard")

    if request.method == "POST":
        client_ip = request.META.get("REMOTE_ADDR", "unknown")
        ip_digest = hashlib.sha256(client_ip.encode()).hexdigest()
        cache_key = f"email-resend:{ip_digest}"

        if not cache.add(cache_key, 1, timeout=3600):
            attempts = cache.incr(cache_key)
            if attempts > 5:
                return HttpResponse(
                    "Too many verification requests. Please try again later.",
                    status=429,
                )

        email = request.POST.get("email", "").strip().lower()

        if email:
            address = (
                EmailAddress.objects.filter(
                    email__iexact=email,
                    verified=False,
                    user__is_active=True,
                )
                .select_related("user")
                .first()
            )
            if address:
                address.send_confirmation(request, signup=True)

        messages.success(
            request,
            "If an unverified account exists for that email address, "
            "a new verification link has been sent.",
        )
        return redirect("resend_verification")

    return render(request, "accounts/resend_verification.html")


def login_page(request):
    """Authenticate users through the Django session framework."""

    if request.user.is_authenticated:
        return redirect("dashboard")

    form = LoginForm(
        request=request,
        data=request.POST if request.method == "POST" else None,
    )

    if request.method == "POST" and form.is_valid():
        user = form.user
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")

        if not form.cleaned_data["remember_me"]:
            request.session.set_expiry(0)

        return redirect("dashboard")

    return render(
        request,
        "accounts/login.html",
        {
            "form": form,
            "google_oauth_enabled": bool(
                settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET
            ),
        },
    )


def register_page(request):
    """Register a user and send an email address confirmation link."""

    if request.user.is_authenticated:
        return redirect("dashboard")

    form = RegistrationForm(data=request.POST if request.method == "POST" else None)

    if request.method == "POST" and form.is_valid():
        try:
            with transaction.atomic():
                user = get_user_model().objects.create_user(
                    email=form.cleaned_data["email"],
                    password=form.cleaned_data["password"],
                    first_name=form.cleaned_data["first_name"],
                    last_name=form.cleaned_data["last_name"],
                )
        except IntegrityError:
            form.add_error(
                "email",
                "An account with this email already exists.",
            )
        else:
            send_signup_verification(request, user)
            messages.success(
                request,
                "Your account has been created. Check your email for a "
                "verification link before signing in.",
            )
            return redirect("account_email_verification_sent")

    return render(
        request,
        "accounts/register.html",
        {
            "form": form,
            "google_oauth_enabled": bool(
                settings.GOOGLE_CLIENT_ID and settings.GOOGLE_CLIENT_SECRET
            ),
        },
    )


@login_required
@require_POST
def logout_page(request):
    """End the current authenticated session."""

    logout(request)
    messages.success(request, "You have been signed out.")
    return redirect("home")


class ListsView(LoginRequiredMixin, TemplateView):
    """Display the authenticated user's lists and their task progress."""

    template_name = "app/lists.html"
    login_url = "login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["lists"] = (
            ToDoList.objects.filter(user=self.request.user)
            .annotate(
                total_tasks=Count("tasks"),
                completed_tasks=Count(
                    "tasks",
                    filter=Q(tasks__is_completed=True),
                ),
                open_tasks=Count(
                    "tasks",
                    filter=Q(tasks__is_completed=False),
                ),
            )
            .order_by("position", "created_at", "id")
        )
        return context


class TaskCollectionView(LoginRequiredMixin, TemplateView):
    """Display all tasks or completed tasks belonging to the current user."""

    template_name = "app/tasks.html"
    login_url = "login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        completed_only = self.kwargs.get("completed", False)

        tasks = Task.objects.filter(
            todo_list__user=self.request.user,
        ).select_related("todo_list", "reminder")

        if completed_only:
            tasks = tasks.filter(is_completed=True)

        task_stats = tasks.aggregate(
            open=Count("id", filter=Q(is_completed=False)),
            completed=Count("id", filter=Q(is_completed=True)),
            priority=Count(
                "id",
                filter=Q(is_completed=False, priority=True),
            ),
        )

        context.update(
            {
                "page_title": ("Completed Tasks" if completed_only else "All Tasks"),
                "task_stats": task_stats,
                "tasks": tasks.order_by(
                    "is_completed",
                    "-priority",
                    "-created_at",
                    "id",
                ),
                "completed_only": completed_only,
            }
        )
        return context


class ListDetailView(LoginRequiredMixin, TemplateView):
    """Display tasks belonging to one of the authenticated user's lists."""

    template_name = "app/list_detail.html"
    login_url = "login"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        todo_list = get_object_or_404(
            ToDoList,
            pk=self.kwargs["pk"],
            user=self.request.user,
        )

        tasks = Task.objects.filter(todo_list=todo_list).select_related(
            "todo_list",
            "reminder",
        )

        task_stats = tasks.aggregate(
            open=Count("id", filter=Q(is_completed=False)),
            completed=Count("id", filter=Q(is_completed=True)),
            priority=Count(
                "id",
                filter=Q(is_completed=False, priority=True),
            ),
        )

        context.update(
            {
                "todo_list": todo_list,
                "task_stats": task_stats,
                "tasks": tasks.order_by(
                    "is_completed",
                    "-priority",
                    "-created_at",
                    "id",
                ),
            }
        )
        return context
