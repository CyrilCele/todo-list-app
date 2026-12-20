# Development Guide

## 1. Purpose

This guide explains how to set up, run, test, and contribute to the To-Do List Application.

The instructions describe the current Django repository and its actual development workflow.

## 2. Prerequisites

Install the following tools:

- Python 3.13
- Git
- uv
- Git Bash on Windows, or a terminal on macOS/Linux

Verify the installations:

```bash
python --version
git --version
uv --version
```

## 3. Clone and install

Clone the repository:

```bash
git clone https://github.com/CyrilCele/todo-list-app.git
cd todo-list-app
```

Install dependencies from the committed lockfile:

```bash
uv sync --locked
```

This installs the application and development dependencies defined in `pyproject.toml`.

## 4. Environment configuration

Create a local environment file:

```bash
cp .env.example .env
```

On Windows Command Prompt, use:

```cmd
copy .env.example .env
```

The development environment uses:

```dotenv
DJANGO_SETTINGS_MODULE=config.settings.development
DJANGO_SECRET_KEY=replace-with-a-local-development-secret
DJANGO_DATABASE_PATH=db.sqlite3

GOOGLE_CLIENT_ID=
GOOGLE_CLIENT_SECRET=

EMAIL_HOST=
EMAIL_PORT=587
EMAIL_HOST_USER=
EMAIL_HOST_PASSWORD=
EMAIL_USE_TLS=True
EMAIL_USE_SSL=False
DEFAULT_FROM_EMAIL=To-Do List App <noreply@example.com>
```

Generate a local secret key:

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Copy the generated value into `.env`.

Google sign-in is optional. Both Google OAuth credentials must be configured to enable it.

For local email testing, SMTP can remain unconfigured. Django's development email backend prints email content in the terminal.

Do not commit `.env` or place production credentials in source files.

## 5. Database setup

Apply the existing database migrations:

```bash
uv run python backend/manage.py migrate
```

Create an administrator account if required:

```bash
uv run python backend/manage.py createsuperuser
```

The application uses a custom email-based user model. Supply an email address when prompted.

## 6. Start the application

Run the Django development server:

```bash
uv run python backend/manage.py runserver
```

Visit:

http://127.0.0.1:8000/

The Django administration interface is available at:

http://127.0.0.1:8000/admin/

Stop the server using `Ctrl+C`.

## 7. Project structure

The main development locations are:

| Path | Purpose |
|---|---|
| `backend/config/` | Django project configuration |
| `backend/apps/accounts/` | User accounts and authentication |
| `backend/apps/pages/` | Server-rendered application pages |
| `backend/apps/tasks/` | Tasks and reminders |
| `backend/apps/todo_lists/` | To-do list management |
| `backend/templates/` | Django HTML templates |
| `backend/static/` | CSS, JavaScript, and other static assets |
| `backend/tests/` | Backend pytest suite |
| `docs/` | Project documentation |

## 8. Running tests

Run the complete backend test suite:

```bash
uv run pytest -v
```

Run a specific test module:

```bash
uv run pytest backend/tests/test_authentication.py -v
```

Other test modules include:

- `test_account_email_flows.py`
- `test_admin.py`
- `test_api_errors.py`
- `test_authentication.py`
- `test_browsable_api.py`
- `test_pages.py`
- `test_process_reminders_command.py`
- `test_reminder_delivery.py`
- `test_reminder_push.py`
- `test_tasks.py`
- `test_todo_lists.py`

Run the suite with coverage:

```bash
uv run coverage run --source=backend/apps,backend/config -m pytest -v
```

Display the coverage report:

```bash
uv run coverage report -m
```

Generate a detailed HTML report:

```bash
uv run coverage html
```

The generated report is available at:

```text
htmlcov/index.html
```

The CI workflow enforces at least 85% coverage.

Record the actual test count and measured coverage in the root README after the final full-suite run. Do not substitute an estimate for a measured result.

## 9. Code quality checks

Run lint checks:

```bash
uv run ruff check .
```

Check formatting:

```bash
uv run ruff format --check .
```

Apply formatting when necessary:

```bash
uv run ruff format .
```

Run Django checks:

```bash
uv run python backend/manage.py check
```

Check for missing migrations:

```bash
uv run python backend/manage.py makemigrations --check --dry-run
```

## 10. Git workflow

Work on a dedicated feature or fix branch rather than directly on `main`.

Update the local main branch:

```bash
git switch main
git pull --ff-only origin main
```

Create a branch:

```bash
git switch -c feat/short-feature-description
```

After implementing and checking the change:

```bash
git add .
git commit -m "Describe the change"
git push -u origin feat/short-feature-description
```

Create a pull request targeting `main`.

Pull requests should be reviewed and the required automated checks should pass before merging.

Useful branch prefixes:

- `feat/` for new functionality.
- `fix/` for bug fixes.
- `docs/` for documentation.
- `test/` for test-related work.
- `refactor/` for code restructuring.

## 11. Continuous integration

The workflow is located at:

```text
.github/workflows/ci.yml
```

It runs on:

- Pull requests targeting `main`.
- Pushes to `main`.
- Manual workflow dispatch.

The workflow installs locked dependencies, checks Ruff linting and formatting, runs the backend test suite with coverage, enforces the 85% threshold, and checks Django configuration and migrations.

## 12. Development guidelines

- Follow the existing Django application boundaries.
- Keep business logic and data access in the backend.
- Enforce user ownership on the server.
- Use Django models and migrations for database changes.
- Use serializers to validate and represent API data.
- Avoid placing secrets in source code.
- Add or update tests when changing behaviour.
- Keep documentation aligned with implemented functionality.
- Run the relevant quality checks before submitting a pull request.

## 13. Troubleshooting

### Dependencies are missing

Run:

```bash
uv sync --locked
```

### Environment variables are not loaded

Check that `.env` exists in the repository root and that `DJANGO_SETTINGS_MODULE` selects the intended settings module.

### Database tables are missing

Run:

```bash
uv run python backend/manage.py migrate
```

### Port 8000 is already in use

Start the server on another port:

```bash
uv run python backend/manage.py runserver 8001
```

Then visit:

http://127.0.0.1:8001/

### Email is not being delivered

For local development, check the terminal output if SMTP is not configured.

For actual SMTP delivery, verify the host, port, credentials, TLS/SSL configuration, and sender address in the local environment file.

Never paste passwords or email credentials into an issue or pull request.

