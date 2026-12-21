# To-Do List Application

A responsive, multi-user task management web application built with **Python 3.13, Django 5.2, Django REST Framework, HTML, CSS, Vanilla JavaScript, and SQLite**.

The application uses a modular Django monolith. Django serves the web pages, static assets, authentication flows, and REST API from one application.

## 1. Project overview

Registered users can:

- Register, verify their email address, log in, and log out.
- Sign in with Google when OAuth credentials are configured.
- Create, rename, reorder, and delete personal to-do lists.
- Create, edit, complete, reopen, and delete tasks.
- Organise tasks using priority.
- View outstanding and recently completed tasks.
- Configure account preferences, including theme and accent colour.
- Configure task reminders and account settings.

Each user's lists and tasks are protected by server-side ownership checks. The backend, not the frontend, enforces access control.

## 2. Technology stack

| Area | Technology |
|---|---|
| Language | Python 3.13 |
| Backend | Django 5.2 |
| REST API | Django REST Framework |
| Frontend | Django templates, HTML5, CSS3, Vanilla JavaScript |
| Database | SQLite |
| Authentication | Django sessions, django-allauth |
| Google sign-in | django-allauth Google provider |
| Dependency management | uv |
| Testing | pytest, pytest-django |
| Coverage | coverage.py |
| Code quality | Ruff |
| CI | GitHub Actions |
| Production hosting | PythonAnywhere |

## 3. Architecture

The project is a **modular Django monolith**. It does not use a separate frontend application, microservices, Docker, or a separate API server.

The main Django applications are:

- `accounts`: custom email-based user model, authentication API, account-related functionality, and validation.
- `todo_lists`: personal to-do list management and ordering.
- `tasks`: task management, priorities, and reminder functionality.
- `pages`: server-rendered pages, dashboard, preferences, settings, and service worker.

The project uses SQLite through Django's configured database settings.

See [Architecture](docs/architecture.md) for the implementation details.

## 4. Repository structure

```text
todo-list-app/
├── backend/
│   ├── config/
│   │   ├── settings/
│   │   │   ├── base.py
│   │   │   ├── development.py
│   │   │   └── production.py
│   │   ├── urls.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── accounts/
│   │   ├── pages/
│   │   ├── tasks/
│   │   └── todo_lists/
│   ├── templates/
│   │   ├── account/
│   │   ├── accounts/
│   │   ├── app/
│   │   ├── includes/
│   │   ├── pages/
│   │   └── base.html
│   ├── static/
│   │   └── js/
│   ├── tests/
│   └── manage.py
├── docs/
│   ├── architecture.md
│   ├── development.md
│   └── deployment.md
├── .github/
│   ├── workflows/
│   │   └── ci.yml
│   └── pull_request_template.md
├── .env.example
├── .gitignore
├── .python-version
├── pyproject.toml
├── uv.lock
└── README.md
```

## 5. Requirements

Before setting up the project, install:

- Python 3.13
- Git
- uv
- Git Bash on Windows, or a terminal on macOS/Linux

Check the installed versions:

```bash
python --version
git --version
uv --version
```

## 6. Run the application locally

### Step 1: Clone the repository

```bash
git clone https://github.com/CyrilCele/todo-list-app.git
cd todo-list-app
```

### Step 2: Install dependencies

```bash
uv sync --locked
```

This installs the dependencies defined in `pyproject.toml` and `uv.lock`.

### Step 3: Create the environment file

On Git Bash, macOS, or Linux:

```bash
cp .env.example .env
```

On Windows Command Prompt:

```cmd
copy .env.example .env
```

The development environment file should contain:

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

For local development, a secret key can be generated using:

```bash
uv run python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
```

Put the generated value in `.env` as `DJANGO_SECRET_KEY`.

Google sign-in is optional. Configure both Google OAuth values to enable it.

When SMTP is not configured, Django uses its console email backend in development. Verification and password-reset messages are printed in the terminal.

**Never commit `.env` or share production credentials.**

### Step 4: Apply database migrations

```bash
uv run python backend/manage.py migrate
```

### Step 5: Create an administrator account (optional)

```bash
uv run python backend/manage.py createsuperuser
```

The custom user model uses email addresses instead of usernames.

### Step 6: Start the development server

```bash
uv run python backend/manage.py runserver
```

Open:

- Application: http://127.0.0.1:8000/
- Django administration: http://127.0.0.1:8000/admin/

Stop the development server with `Ctrl+C`.

### Public demo account

Use the following demo account to explore the application:

| Field | Demo credential |
|---|---|
| Email | `nkululeko.cele@gmail.com` |
| Password | `SecurePassword123!` |

This account is intended for demonstration and testing only. The credentials are public and may be used by anyone. Do not store personal or sensitive information in this account.

## 7. Testing

The backend test suite is located in `backend/tests/`.

Run the complete test suite:

```bash
uv run pytest -v
```

Run tests with coverage:

```bash
uv run coverage run --source=backend/apps,backend/config -m pytest -v
```

Display the coverage report:

```bash
uv run coverage report -m
```

Generate an HTML coverage report:

```bash
uv run coverage html
```

Open `htmlcov/index.html` in a browser to inspect the detailed report.

### Final verification results

The following figures were recorded after the final full-suite run:

| Measurement | Final result |
|---|---|
| Backend tests passed | **284** |
| Backend tests failed | **0** |
| Statement coverage | **91%** |
| Coverage threshold | 85% |
| Test framework | pytest |
| Coverage tool | coverage.py |

The CI workflow enforces a minimum coverage threshold of 85%.

## 8. Code quality and Django checks

Run Ruff lint checks:

```bash
uv run ruff check .
```

Check formatting:

```bash
uv run ruff format --check .
```

Run Django's configuration checks:

```bash
uv run python backend/manage.py check
```

Check migration consistency:

```bash
uv run python backend/manage.py makemigrations --check --dry-run
```

## 9. Continuous integration

GitHub Actions runs the backend quality and test workflow for pull requests targeting `main`, pushes to `main`, and manual workflow dispatches.

The workflow performs:

1. Repository checkout.
2. Python setup using `.python-version`.
3. uv installation.
4. Locked dependency installation.
5. Ruff lint checks.
6. Ruff formatting checks.
7. Backend tests with coverage.
8. Minimum 85% coverage enforcement.
9. Django configuration checks.
10. Migration consistency checks.

Workflow file: `.github/workflows/ci.yml`.

## 10. Git collaboration

The project uses Git and GitHub for version control and collaboration.

Development should take place on feature branches. Changes should be submitted through pull requests targeting `main`.

Suggested branch naming:

```text
feat/short-feature-description
fix/short-bug-description
docs/short-documentation-description
test/short-test-description
```

Example:

```bash
git switch main
git pull --ff-only origin main
git switch -c feat/example-feature
```

After making changes:

```bash
git add .
git commit -m "Describe the change"
git push -u origin feat/example-feature
```

Open a pull request on GitHub and wait for the required review and checks before merging.

Do not claim that a particular branch protection setting is active unless it has been verified in the repository's GitHub settings.

## 11. Security considerations

- Authentication is handled through Django and django-allauth.
- The custom user model uses unique email addresses.
- Passwords are validated using Django's configured password validators.
- Authenticated API access is protected by DRF authentication and permission settings.
- User ownership is enforced by backend querysets and views.
- CSRF protection is enabled for session-authenticated requests.
- Production settings require a secret key and explicitly configured allowed hosts.
- Production email credentials and OAuth secrets must be stored outside version control.
- HTTPS and secure cookie settings are enabled for production.

## 12. Deployment

The production application is hosted on PythonAnywhere.

Deployment instructions, environment variables, migrations, static files, and post-deployment checks are documented in [Deployment](docs/deployment.md).

## 13. Developer documentation

| Document | Purpose |
|---|---|
| [Architecture](docs/architecture.md) | Implemented architecture, applications, data models, and request flow |
| [Development](docs/development.md) | Local setup, testing, code quality, and contribution workflow |
| [Deployment](docs/deployment.md) | Production configuration and deployment procedure |

## 14. Project status

This repository contains the implemented Django application and its supporting documentation.

Final verification on the submission branch: **284 backend tests passed, 0 failed, with 91% statement coverage.**

