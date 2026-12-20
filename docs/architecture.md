# Application Architecture

## 1. Overview

The To-Do List Application is implemented as a modular Django monolith.

Django handles server-rendered pages, authentication, static assets, database access, and REST API endpoints within one deployable application.

The frontend uses Django templates, HTML, CSS, and Vanilla JavaScript. JavaScript communicates with the Django REST Framework API where interactive operations are required.

The application uses SQLite as its database.

This document describes the architecture implemented in the repository, rather than proposed or unimplemented components.

## 2. Technology stack

| Layer | Implementation |
|---|---|
| Programming language | Python 3.13 |
| Web framework | Django 5.2 |
| REST API | Django REST Framework |
| Authentication | Django authentication and django-allauth |
| Social authentication | Google provider through django-allauth |
| Frontend | Django templates, HTML, CSS, Vanilla JavaScript |
| Database | SQLite |
| Dependency management | uv |
| Testing | pytest and pytest-django |
| Coverage | coverage.py |
| Code quality | Ruff |
| CI | GitHub Actions |
| Hosting | PythonAnywhere |

## 3. Architectural structure

The application is divided into four Django applications.

### 3.1 Accounts

Location: `backend/apps/accounts/`

Responsibilities:

- Custom user model.
- Email-based account identity.
- User registration and authentication API.
- Login, logout, and current-user endpoints.
- Password validation.
- Account-related validation and services.
- Push subscription data model and related API endpoints.

The custom `User` model extends Django's `AbstractUser`, removes the username field, and uses a unique email address as its login identifier.

It also stores user preferences, including theme and accent colour.

The application integrates with django-allauth for account email flows and Google social authentication.

### 3.2 To-do lists

Location: `backend/apps/todo_lists/`

Responsibilities:

- Create personal lists.
- Retrieve lists belonging to the authenticated user.
- Rename and delete lists.
- Maintain list ordering.
- Provide list-related API endpoints.
- Include task endpoints under the relevant list.

The `ToDoList` model belongs to a user through a foreign key.

List ordering is controlled through the `position` field, with creation time and ID used as additional ordering fields.

### 3.3 Tasks

Location: `backend/apps/tasks/`

Responsibilities:

- Create tasks within lists.
- Retrieve tasks.
- Update task descriptions and completion status.
- Delete tasks.
- Store task priority.
- Manage task reminders.
- Track reminder delivery status and attempts.
- Provide task and reminder API endpoints.
- Provide reminder-related management commands and services.

The `Task` model belongs to a to-do list.

A `Reminder` is associated with a task through a one-to-one relationship. Reminder records store their scheduled time, delivery channel selections, delivery statuses, retry information, and timestamps.

### 3.4 Pages

Location: `backend/apps/pages/`

Responsibilities:

- Render the home page.
- Render registration and login pages.
- Render the dashboard.
- Render task and list pages.
- Render preferences and account settings pages.
- Handle page-level forms and preferences.
- Serve the service worker.

This application provides the server-rendered interface used by the browser.

## 4. Data model

The primary application models are:

| Model | Application | Purpose |
|---|---|---|
| `User` | accounts | Stores account identity and user preferences |
| `PushSubscription` | accounts | Stores a user's browser push subscription |
| `ToDoList` | todo_lists | Stores a personal task list |
| `Task` | tasks | Stores an individual task |
| `Reminder` | tasks | Stores scheduled reminder and delivery information |

### 4.1 Relationships

- A user can own multiple to-do lists.
- A to-do list can contain multiple tasks.
- A task can have one reminder.
- A user can have multiple push subscriptions.

Deleting a user cascades to their lists and subscriptions. Deleting a list cascades to its tasks. Deleting a task cascades to its reminder.

## 5. Request and application flow

### 5.1 Server-rendered pages

1. A browser requests a page.
2. Django's URL configuration routes the request to the relevant view.
3. The view checks authentication and retrieves the required data.
4. Django renders the relevant template.
5. The browser receives the HTML and static assets.

### 5.2 API requests

1. Browser JavaScript sends an HTTP request to the API.
2. Django routes the request to the relevant application.
3. DRF authentication and permission checks are applied.
4. The view retrieves or updates data using Django models and querysets.
5. Serializers validate and represent API data.
6. The API returns a response to the browser.

### 5.3 Data ownership

List and task access is restricted by backend ownership checks.

The API must not rely on client-side filtering or hidden interface elements to protect user data.

## 6. URL structure

The root URL configuration is in `backend/config/urls.py`.

| URL prefix | Responsibility |
|---|---|
| `/` | Server-rendered application pages |
| `/accounts/` | django-allauth account routes |
| `/admin/` | Django administration |
| `/api-auth/` | DRF browsable API authentication |
| `/api/v1/auth/` | Authentication API |
| `/api/v1/tasks/search/` | Task search |
| `/api/v1/lists/` | List API and nested task API |

The pages application provides routes including:

- `/`
- `/login/`
- `/register/`
- `/dashboard/`
- `/tasks/`
- `/completed/`
- `/lists/`
- `/preferences/`
- `/settings/`
- `/service-worker.js`

The authentication API includes registration, login, logout, current-user, and push-subscription endpoints.

The list API provides list creation, retrieval, ordering, and detail operations. Task operations are nested under individual lists.

## 7. Settings architecture

Settings are separated by environment:

| File | Purpose |
|---|---|
| `backend/config/settings/base.py` | Shared Django configuration |
| `backend/config/settings/development.py` | Local development configuration |
| `backend/config/settings/production.py` | Production configuration |

The environment variable `DJANGO_SETTINGS_MODULE` selects the settings module.

The development environment is configured through `.env.example` and `.env`.

Production configuration requires explicit environment values for the secret key, allowed hosts, trusted CSRF origins, and email delivery.

## 8. Static assets and templates

Templates are stored in `backend/templates/`.

The templates are grouped into:

- `account/`: django-allauth account and email templates.
- `accounts/`: application login and registration templates.
- `app/`: authenticated application pages.
- `includes/`: reusable template fragments.
- `pages/`: public pages.

Static assets are stored in `backend/static/`.

JavaScript modules include API communication, application shell behaviour, dashboard interactions, list management, password visibility, preferences, reminders, search, and task management.

Production static files are collected into `backend/staticfiles/`.

## 9. Database and migrations

The application uses Django's ORM and SQLite.

Database configuration is controlled through `DJANGO_DATABASE_PATH`.

Migrations are maintained within the relevant Django applications.

Apply migrations with:

```bash
uv run python backend/manage.py migrate
```

Check migration consistency with:

```bash
uv run python backend/manage.py makemigrations --check --dry-run
```

## 10. Security architecture

The application uses:

- Django authentication.
- Session-based authentication.
- DRF authentication and permissions.
- CSRF middleware.
- Server-side user ownership checks.
- Django password validators and custom password complexity validation.
- Secure session and CSRF cookie settings.
- Production HTTPS redirection and secure cookie settings.

Production configuration validates required environment values and does not permit wildcard allowed hosts.

## 11. Testing and quality assurance

Backend tests are stored in `backend/tests/`.

The project uses pytest, pytest-django, coverage.py, and Ruff.

The CI workflow runs:

- Ruff lint checks.
- Ruff formatting checks.
- Backend tests with coverage.
- Minimum 85% coverage enforcement.
- Django configuration checks.
- Migration consistency checks.

The final measured coverage and test count are recorded in the root README after the final full-suite run.

## 12. Deployment architecture

The application is deployed to PythonAnywhere.

The production deployment uses:

- Django's WSGI application.
- Production settings.
- SQLite.
- Python virtual environment.
- Environment-based configuration.
- Collected static files.
- SMTP email delivery.

See [deployment.md](deployment.md) for the operational deployment procedure.

