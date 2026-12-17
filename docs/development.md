# Development Guide

## 1. Requirements

Install the following tools:

- Python 3.13
- [uv](https://docs.astral.sh/uv/)
- Git
- Git Bash on Windows, or a compatible terminal

Docker is not required for local development.

## 2. Initial Setup

Clone the public repository:

```bash
git clone https://github.com/CyrilCele/todo-list-app.git
cd todo-list-app
```

Install the project dependencies:

```bash
uv sync --locked
```

## 3. Django Project Structure

The Django project is located in `backend/`.

```text
backend/
├── apps/
│   ├── accounts/
│   ├── todo_lists/
│   └── tasks/
├── config/
│   └── settings/
│       ├── __init__.py
│       ├── base.py
│       ├── development.py
│       └── production.py
├── static/
├── templates/
└── manage.py
```

Settings are separated by environment:

- `base.py` — shared Django configuration.
- `development.py` — local development settings.
- `production.py` — production security and deployment settings.

The local development settings are selected automatically by `manage.py`.

## 4. Django Checks

Run Django's system checks:

```bash
uv run python backend/manage.py check
```

Run Ruff linting:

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

## 5. Database

The project uses SQLite for local development.

The default database location is:

```text
backend/db.sqlite3
```

The database file must not be committed to Git.

**Important:** The custom user model must be implemented before the first database migration. Do not run migrations until the team has completed and reviewed the initial models.

Once the models and initial migrations are ready and approved, run:

```bash
uv run python backend/manage.py makemigrations
uv run python backend/manage.py migrate
```

## 6. Running the Development Server

After the initial migrations have been approved and applied, start the server:

```bash
uv run python backend/manage.py runserver
```

Open the application at:

```text
http://127.0.0.1:8000/
```

Stop the server with `Ctrl+C`.

## 7. Testing

Run the test suite:

```bash
uv run pytest
```

Run tests with coverage:

```bash
uv run coverage run -m pytest
uv run coverage report
```

## 8. Dependency Management

Use `uv` to manage dependencies.

Add a production dependency:

```bash
uv add package-name
```

Add a development dependency:

```bash
uv add --dev package-name
```

After changing dependencies, commit both:

- `pyproject.toml`
- `uv.lock`

Do not use `pip` to manage project dependencies.

## 9. Git Workflow

Follow the repository's branch protection and pull request requirements.

1. Start from an updated `main` branch.
2. Create a short-lived feature branch.
3. Make focused changes.
4. Run the relevant checks and tests.
5. Commit and push your branch.
6. Open a pull request against `main`.
7. Obtain the required independent approval.
8. Merge only after required checks and review requirements are satisfied.

Do not commit directly to `main`.

## 10. Security Guidelines

- Never commit `.env` files, database files, credentials, or secret keys.
- Keep development and production settings separate.
- Do not disable CSRF protection to work around errors.
- Enforce list and task ownership on the server.
- Never rely on frontend checks alone for authorization.
- Keep dependencies and the lockfile synchronized.
