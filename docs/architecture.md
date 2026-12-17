# Architecture v1.1 — To-Do List Application

**Status:** Approved, amended to v1.1
**Version:** 1.0
**Hosting:** PythonAnywhere
**Repository:** Public GitHub repository
**Backend:** Django 5.2 LTS + Django REST Framework
**Frontend:** Vanilla HTML, CSS, and JavaScript
**Database:** SQLite

## 1. Architectural approach

The application will use a modular Django monolith.

Django will serve the HTML pages, static assets, and REST API from the same origin. The frontend will use Vanilla JavaScript to communicate with the REST API.

We will not introduce a separate frontend framework, separate frontend hosting, microservices, or a second authentication system.

This keeps the application straightforward to develop, test, secure, and deploy.

## 2. Technology decisions

| Area                  | Decision                          |
| --------------------- | --------------------------------- |
| Language              | Python 3.13                       |
| Dependency management | uv                                |
| Backend framework     | Django 5.2 LTS                    |
| API                   | Django REST Framework             |
| Database              | SQLite                            |
| Frontend              | HTML5, CSS3, Vanilla JavaScript   |
| Authentication        | Django session authentication     |
| Local environment     | Git Bash and uv                   |
| Production hosting    | PythonAnywhere                    |
| Production database   | SQLite                            |
| Containerization      | Not required for production       |
| Version control       | Git and public GitHub repository |
| CI                    | GitHub Actions                    |
| Code quality          | Ruff                              |
| Testing               | pytest, pytest-django, coverage   |

Dependencies are managed through `pyproject.toml` and the committed `uv.lock`. Do not manage the same environment independently with pip.

## 3. Repository structure

```text
todo-list-app/
├── backend/
│   ├── config/
│   │   ├── settings/
│   │   │   ├── __init__.py
│   │   │   ├── base.py
│   │   │   ├── development.py
│   │   │   └── production.py
│   │   ├── __init__.py
│   │   ├── urls.py
│   │   ├── asgi.py
│   │   └── wsgi.py
│   ├── apps/
│   │   ├── __init__.py
│   │   ├── accounts/
│   │   ├── todo_lists/
│   │   └── tasks/
│   ├── templates/
│   │   ├── base.html
│   │   ├── auth/
│   │   │   ├── login.html
│   │   │   └── register.html
│   │   └── todo/
│   │       └── dashboard.html
│   ├── static/
│   │   ├── css/
│   │   ├── js/
│   │   │   ├── api/
│   │   │   ├── auth/
│   │   │   ├── lists/
│   │   │   └── tasks/
│   │   └── images/
│   ├── tests/
│   │   ├── __init__.py
│   │   ├── test_authentication.py
│   │   ├── test_lists.py
│   │   └── test_tasks.py
│   └── manage.py
├── docs/
│   ├── architecture.md
│   ├── development.md
│   └── deployment.md
├── scripts/
│   └── wait_for_db.py
├── .github/
│   ├── workflows/
│   │   ├── ci.yml
│   │   └── deploy.yml
│   ├── ISSUE_TEMPLATE/
│   └── pull_request_template.md
├── .vscode/
│   └── extensions.json
├── .env.example
├── .gitignore
├── .dockerignore
├── .editorconfig
├── .python-version
├── Dockerfile
├── docker-compose.yml
├── pyproject.toml
├── uv.lock
├── README.md
└── LICENSE
```

Each Django app will contain its own models, migrations, serializers, views, URLs, permissions, admin configuration, and app-level tests as appropriate.

## 4. Application boundaries

### Accounts

Responsible for:

- User registration.
- Login and logout.
- Session-based authentication.
- The custom user model.
- Account-related validation.

A custom user model based on Django's `AbstractUser` will be created before the first database migration. Email addresses will be unique.

### To-do lists

Responsible for:

- Creating lists.
- Listing the authenticated user's lists.
- Renaming lists.
- Deleting lists.
- Returning each list's open-task count.

Every list belongs to exactly one user.

### Tasks

Responsible for:

- Creating tasks within a list.
- Listing tasks in a list.
- Updating task details.
- Deleting tasks.
- Marking tasks complete or incomplete.

Every task belongs to exactly one list. Its ownership is determined through that list.

## 5. API conventions

All API endpoints use the `/api/v1/` prefix.

Initial endpoint groups:

- `/api/v1/auth/` — registration, login, logout, and authentication status.
- `/api/v1/lists/` — list CRUD operations.
- `/api/v1/lists/{list_id}/tasks/` — task operations within a list.

The API will use JSON requests and responses. Authentication will use Django sessions, with CSRF protection for state-changing requests.

## 6. Security and data isolation

The server is the authority for ownership and access control.

- Users may only retrieve and modify their own lists.
- Users may only retrieve and modify tasks belonging to their own lists.
- Object ownership must be enforced in server-side querysets and permission checks.
- Client-supplied user IDs must never determine ownership.
- Unauthenticated requests to private application data must be rejected.
- CSRF protection must remain enabled for session-authenticated state-changing requests.
- Production secrets must be supplied through environment variables.
- Production must use `DEBUG=False` and HTTPS.
- Passwords must be handled using Django's built-in password hashing and validation.

Tests must verify that one user cannot access another user's lists or tasks.

## 7. Frontend conventions

Django templates provide the page structure. Vanilla JavaScript handles interactive behavior and API requests.

JavaScript will be organized by responsibility:

- `api/` — shared API request and CSRF handling.
- `auth/` — login and registration behavior.
- `lists/` — list interactions.
- `tasks/` — task interactions.

The interface must be responsive and usable on desktop, tablet, and mobile screens.

## 8. Environments and configuration

Settings are separated into:

- `base.py` — shared configuration.
- `development.py` — local development settings.
- `production.py` — secure production settings.

Environment-specific values must not be hardcoded into source files. `.env.example` documents required variables; `.env` is local-only and must never be committed.

SQLite is used for both local development and production. The database file must be stored on persistent storage and included in a regular backup process.

## 9. Testing and quality

Tests will cover:

- Registration, login, logout, and session persistence.
- List creation, retrieval, updates, and deletion.
- Task creation, retrieval, updates, deletion, and completion.
- Open-task counts.
- Authentication requirements.
- Cross-user data isolation.
- Invalid input and relevant error responses.

Ruff is used for linting and formatting. pytest and pytest-django are used for automated tests.

## 10. CI/CD

### Continuous integration

GitHub Actions will run on pushes and pull requests.

The CI pipeline will:

1. Check out the repository.
2. Set up the pinned Python version and uv.
3. Install dependencies from the lockfile.
4. Run Ruff checks.
5. Run Django checks and automated tests against SQLite.
6. Run Django checks and automated tests.
7. Verify the production configuration passes validation.

### Continuous deployment

Production deployment will be configured for PythonAnywhere using Django's WSGI interface.

The intended flow is:

1. Changes are merged into `main`.
2. CI must pass.
3. The production application is built and deployed.
4. Database migrations are applied as part of the controlled release process.
5. A health check verifies the deployment.

The PythonAnywhere deployment procedure and production configuration will be documented in `docs/deployment.md`.

## 11. Git workflow

- `main` is the stable branch.
- Work is done on short-lived feature branches.
- Changes are merged through pull requests.
- CI must pass before merging.
- Use Conventional Commit-style messages, for example:
  - `feat: add user registration`
  - `fix: prevent cross-user task access`
  - `test: cover list ownership`
  - `docs: update deployment guide`

## 12. Architecture change policy

This document is the approved baseline for version 1.0.

Normal feature work may add files and implementation details within the agreed modules.

Changes to the technology stack, application boundaries, authentication approach, deployment architecture, or repository layout require an explicit architecture decision and an update to this document.

**Architecture v1.0**
