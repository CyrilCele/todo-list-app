# Deployment Guide

## 1. Overview

The To-Do List Application is deployed to PythonAnywhere.

The production environment runs Django using WSGI, SQLite, a Python virtual environment, and environment-based configuration.

Production settings are defined in:

```text
backend/config/settings/production.py
```

The production deployment must use HTTPS and must not use development credentials or settings.

## 2. Deployment requirements

Before deployment, ensure that:

- The intended changes have been merged into `main`.
- The backend test suite passes.
- Ruff checks pass.
- Django configuration checks pass.
- Migration consistency checks pass.
- Production environment variables are configured.
- The PythonAnywhere virtual environment has the project dependencies installed.

## 3. Production configuration

Set the following environment variables in the production `.env` file.

| Variable | Purpose |
|---|---|
| `DJANGO_SETTINGS_MODULE` | Must select `config.settings.production` |
| `DJANGO_SECRET_KEY` | Production Django secret key |
| `DJANGO_ALLOWED_HOSTS` | Comma-separated allowed hostnames |
| `CSRF_TRUSTED_ORIGINS` | Comma-separated trusted HTTPS origins |
| `DJANGO_DATABASE_PATH` | Production SQLite database path |
| `EMAIL_HOST` | SMTP server hostname |
| `EMAIL_PORT` | SMTP server port |
| `EMAIL_HOST_USER` | SMTP username |
| `EMAIL_HOST_PASSWORD` | SMTP password or application password |
| `EMAIL_USE_TLS` | Whether SMTP TLS is enabled |
| `EMAIL_USE_SSL` | Whether SMTP SSL is enabled |
| `DEFAULT_FROM_EMAIL` | Sender address used by the application |
| `GOOGLE_CLIENT_ID` | Optional Google OAuth client ID |
| `GOOGLE_CLIENT_SECRET` | Optional Google OAuth client secret |

The production settings require the secret key, allowed hosts, trusted CSRF origins, and SMTP configuration.

Configure both Google OAuth credentials if Google sign-in is required.

Do not commit the production `.env` file or expose its contents.

## 4. PythonAnywhere application configuration

Configure the PythonAnywhere web application to use:

- The repository's Python virtual environment.
- The Django WSGI configuration.
- `config.settings.production`.
- The project's production environment variables.
- The collected static files directory.

The repository's WSGI entry point is:

```text
backend/config/wsgi.py
```

The production static files directory is:

```text
backend/staticfiles/
```

The static URL is:

```text
/static/
```

Configure the PythonAnywhere static files mapping to point `/static/` to the absolute path of `backend/staticfiles/`.

## 5. Update the deployed application

After the changes have been merged into `main`, open a PythonAnywhere Bash console.

Navigate to the deployed repository:

```bash
cd ~/todo-list-app
```

Pull the latest changes:

```bash
git pull --ff-only origin main
```

Activate the virtual environment:

```bash
source .venv/bin/activate
```

Install or synchronise dependencies:

```bash
uv sync --locked
```

Change into the backend directory:

```bash
cd backend
```

Apply database migrations:

```bash
python manage.py migrate
```

Collect static files:

```bash
python manage.py collectstatic --noinput
```

## 6. Reload the web application

In the PythonAnywhere dashboard:

1. Open the Web tab.
2. Select the deployed application.
3. Confirm the WSGI and virtual environment configuration.
4. Confirm the static files mapping.
5. Click Reload.

Wait for the reload to finish before testing the application.

## 7. Post-deployment verification

Open the public HTTPS application URL and verify the following.

### Application availability

- The home page loads.
- Static CSS and JavaScript assets load correctly.
- No unexpected server error is displayed.

### Authentication

- Registration works.
- Email verification works when SMTP is configured.
- Login and logout work.
- Password reset works.
- Google sign-in works if OAuth is configured.

### Application functionality

- Users can create and manage their own lists.
- Users can create and update tasks.
- Task completion and reopening work.
- Dashboard content displays correctly.
- Preferences and account settings save correctly.
- Users cannot access another user's private lists or tasks.

### Administration

If an administrator account has been configured, verify that the Django administration interface is accessible to authorised staff.

### Security

- The application is served over HTTPS.
- Production settings are active.
- The production secret key and credentials are not exposed.
- Secure cookie and CSRF settings are enabled.
- The allowed-host configuration contains only the intended hostnames.

## 8. Database and backup considerations

The production database uses SQLite.

Back up the database before deploying changes that include migrations or potentially destructive data operations.

Keep backups outside the publicly served static files directory and restrict access to them.

A deployment should not overwrite the production database with a local development database.

## 9. Troubleshooting

### Application returns a server error

Check the PythonAnywhere error log and application log.

Verify:

- The active virtual environment.
- The configured Django settings module.
- Required production environment variables.
- Database availability and permissions.
- Migration status.

### Static files are missing

Run:

```bash
python manage.py collectstatic --noinput
```

Then verify the `/static/` mapping in the PythonAnywhere Web tab and reload the application.

### Database errors occur

Check the configured `DJANGO_DATABASE_PATH`, file permissions, and migration status.

Run:

```bash
python manage.py showmigrations
```

Apply outstanding migrations when appropriate:

```bash
python manage.py migrate
```

### Email delivery fails

Verify the SMTP hostname, port, username, password, sender address, and TLS/SSL configuration.

Do not expose SMTP credentials when troubleshooting.

### Changes are not visible

Confirm that the latest commit has been pulled and that the PythonAnywhere web application has been reloaded.

## 10. Deployment checklist

- [ ] Changes merged into `main`.
- [ ] CI checks passed.
- [ ] Production environment variables verified.
- [ ] Database backup completed.
- [ ] Latest code pulled.
- [ ] Dependencies synchronised.
- [ ] Migrations applied.
- [ ] Static files collected.
- [ ] PythonAnywhere web application reloaded.
- [ ] HTTPS application URL verified.
- [ ] Authentication and core task functionality tested.
- [ ] Application and error logs checked.

