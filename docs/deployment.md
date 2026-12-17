# Deployment Guide

## 1. Hosting

The application is deployed on **PythonAnywhere**.

The production environment uses:

- Django 5.2 LTS
- Django REST Framework
- SQLite
- Django WSGI
- HTTPS

Docker is not required for production deployment.

## 2. Production Requirements

Before deploying, confirm that:

- The required application features have been implemented.
- The custom user model is complete.
- Database migrations have been created and reviewed.
- Tests pass.
- Ruff checks pass.
- Production settings are configured.
- Production secrets are available as environment variables.
- HTTPS is enabled.

Do not deploy unfinished database migrations or unreviewed changes.

## 3. PythonAnywhere Configuration

### 3.1 Create an Account

Create a PythonAnywhere account:

https://www.pythonanywhere.com/

### 3.2 Connect the Repository

Clone the public GitHub repository into your PythonAnywhere account:

```bash
git clone https://github.com/CyrilCele/todo-list-app.git
```

Navigate into the repository:

```bash
cd todo-list-app
```

### 3.3 Create a Virtual Environment

Create a virtual environment using the project's Python version:

```bash
uv venv
```

Install locked dependencies:

```bash
uv sync --locked
```

Ensure the virtual environment uses a Python version compatible with the project.

### 3.4 Configure the Web Application

In the PythonAnywhere Web tab:

1. Create a new web application.
2. Select the manual configuration option.
3. Select a supported Python version compatible with the project.
4. Configure the WSGI file to point to the project's Django application.
5. Set the virtual environment path to the project's virtual environment.

The Django WSGI file is located at:

```text
backend/config/wsgi.py
```

The PythonAnywhere WSGI configuration must add the `backend` directory to Python's import path and use the production settings module.

## 4. Production Environment Variables

Configure the following environment variables in the production environment:

```env
DJANGO_SETTINGS_MODULE=config.settings.production
DJANGO_SECRET_KEY=replace-with-a-secure-production-secret
DJANGO_ALLOWED_HOSTS=your-domain.pythonanywhere.com
DJANGO_CSRF_TRUSTED_ORIGINS=https://your-domain.pythonanywhere.com
DJANGO_DATABASE_PATH=/home/yourusername/path/to/persistent/db.sqlite3
```

Replace placeholder values with the actual production values.

**Security requirements:**

- Never commit production secrets to GitHub.
- Never use the development secret key in production.
- Keep `DEBUG` disabled in production.
- Configure `ALLOWED_HOSTS` correctly.
- Configure trusted HTTPS origins correctly.

The database path must point to a writable, persistent location. Confirm that the production settings support the `DJANGO_DATABASE_PATH` variable before relying on it.

## 5. Database Persistence and Migrations

The production database uses SQLite.

The database file must:

- Be stored on persistent storage.
- Be writable by the Django application.
- Be excluded from Git.
- Be backed up regularly.
- Never be stored in a temporary deployment directory.

Before applying migrations:

1. Confirm that the deployment contains the reviewed migration files.
2. Back up the existing production database.
3. Apply migrations.
4. Verify that the application works correctly.

Run migrations with:

```bash
uv run python backend/manage.py migrate
```

Do not run `makemigrations` directly in production. Generate migrations during development, review them, and commit them to the repository.

## 6. Static Files

Collect static files before deployment or whenever static assets change:

```bash
uv run python backend/manage.py collectstatic --noinput
```

Configure PythonAnywhere's static file mappings to serve the collected files from the configured `STATIC_ROOT`.

The production static files directory must match the path configured in Django settings.

## 7. Deployment Procedure

Use this procedure for each production release:

1. Complete development on a feature branch.
2. Run tests and code-quality checks.
3. Push the branch and open a pull request.
4. Obtain the required independent review and approval.
5. Merge the approved pull request into `main`.
6. Pull the latest approved `main` branch on PythonAnywhere.
7. Synchronize dependencies using the committed lockfile.
8. Confirm production environment variables.
9. Back up the production database.
10. Apply database migrations.
11. Collect static files.
12. Reload the PythonAnywhere web application.
13. Verify the deployed application over HTTPS.

Install dependencies using:

```bash
uv sync --locked
```

Apply migrations:

```bash
uv run python backend/manage.py migrate
```

Collect static files:

```bash
uv run python backend/manage.py collectstatic --noinput
```

Reload the web application from the PythonAnywhere Web tab.

## 8. Production Verification

After deployment, verify:

- The application loads over HTTPS.
- Registration works.
- Login and logout work.
- Authenticated sessions persist.
- Users can create, edit, and delete lists.
- Users can create, edit, delete, and complete tasks.
- Open-task counts are correct.
- Users cannot access another user's data.
- Static files load correctly.
- Database changes persist after reloads.

Use the designated judge/test account and sample data to verify the required functionality.

## 9. Security and Maintenance

- Keep `DEBUG=False` in production.
- Use a strong, private production secret key.
- Restrict allowed hosts.
- Enforce HTTPS.
- Keep CSRF protection enabled.
- Never expose the SQLite database publicly.
- Back up the database regularly.
- Keep dependencies updated.
- Review application logs after deployment.
- Test database backups periodically.

## 10. Deployment Responsibility

Production deployments must follow the repository's pull request and review policy.

No developer should deploy unreviewed changes directly from an individual feature branch.

The `main` branch is the source of truth for production releases.
