# To-Do List Application

A responsive, multi-user To-Do List web application built with **Python, Django, Django REST Framework, Vanilla HTML/CSS/JavaScript, and PostgreSQL**.

This repository is maintained by a team of four developers.

This README is our shared developer handbook. It explains the application, technical architecture, development environment, dependency management, Git collaboration process, code review requirements, and branch protection rules.

**Important: `main` is a protected branch. No developer, including the repository owner, may push directly to it.**

---

## 1. Project Overview

The application allows registered users to manage their personal to-do lists and tasks.

### Functional requirements

Users must be able to:

- Register an account.
- Log in and log out.
- Maintain an authenticated session.
- Create, view, rename, and delete personal to-do lists.
- Create, view, edit, and delete tasks.
- Mark tasks as completed or incomplete.
- View the number of outstanding tasks in each list.
- Access their information across devices after signing in.

### Data privacy

Every user must only access their own lists and tasks.

This restriction must be enforced by the Django backend through server-side querysets and permission checks. Hiding another user's information in the frontend is not sufficient.

---

## 2. Technology Stack

| Area                   | Technology                      |
| ---------------------- | ------------------------------- |
| Programming language   | Python 3.13                     |
| Backend framework      | Django 5.2 LTS                  |
| REST API               | Django REST Framework           |
| Frontend               | HTML5, CSS3, Vanilla JavaScript |
| Database               | PostgreSQL                      |
| Authentication         | Django session authentication   |
| Dependency management  | uv                              |
| Local environment      | Git Bash, uv, Docker Compose    |
| Production hosting     | Render                          |
| Production database    | Render PostgreSQL               |
| Containerization       | Docker                          |
| Version control        | Git                             |
| Remote repository      | Public GitHub repository        |
| Continuous integration | GitHub Actions                  |
| Code quality           | Ruff                            |
| Testing                | pytest, pytest-django, coverage |

### Architectural approach

The application uses a **modular Django monolith**.

Django serves the HTML pages, static assets, and REST API from the same origin. Vanilla JavaScript communicates with the REST API.

We are not introducing a separate frontend framework, separate frontend hosting, microservices, or a second authentication system.

See [Architecture v1.0](docs/architecture.md) for the approved technical decisions.

---

## 3. Repository Structure

The approved repository structure is:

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

### Django application responsibilities

**accounts**

Responsible for:

- User registration.
- Login and logout.
- Session authentication.
- The custom user model.
- Account-related validation.

**todo_lists**

Responsible for:

- Creating lists.
- Retrieving the authenticated user's lists.
- Renaming lists.
- Deleting lists.
- Returning open-task counts.

**tasks**

Responsible for:

- Creating tasks within lists.
- Retrieving tasks.
- Updating task details.
- Deleting tasks.
- Marking tasks complete or incomplete.

Each Django app should contain its own relevant models, migrations, serializers, views, URLs, permissions, admin configuration, and tests.

---

## 4. Development Environment

### Prerequisites

Every developer must have the following installed:

- Git
- GitHub CLI (`gh`)
- Python 3.13
- uv
- Docker Desktop
- Access to the public GitHub repository

Verify the installations:

```bash
git --version
gh --version
python --version
uv --version
docker --version
```

### Installing uv

We use **uv**, developed by Astral, to manage Python versions, project dependencies, virtual environments, and the dependency lockfile.

All developers must use uv for project dependency management. This keeps everyone's development environment consistent.

#### Windows

Open PowerShell and run:

```powershell
winget install --id astral-sh.uv -e
```

Alternatively, use the official standalone installer:

```powershell
powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
```

After installation:

1. Close PowerShell and Git Bash.
2. Open Git Bash again.
3. Verify the installation:

```bash
uv --version
```

#### macOS

Open Terminal and run:

```bash
brew install uv
```

Alternatively:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Verify:

```bash
uv --version
```

#### Linux

Run:

```bash
curl -LsSf https://astral.sh/uv/install.sh | sh
```

Verify:

```bash
uv --version
```

If the `uv` command is not recognized, follow the installer instructions to add its installation directory to your PATH, then reopen your terminal.

Official installation instructions:

https://docs.astral.sh/uv/getting-started/installation/

---

## 5. Understanding and Using uv

We use uv instead of manually managing virtual environments and installing packages with pip.

### Important project files

| File              | Purpose                                         |
| ----------------- | ----------------------------------------------- |
| `pyproject.toml`  | Defines project metadata and dependencies       |
| `uv.lock`         | Records exact resolved dependency versions      |
| `.python-version` | Defines the project's Python version            |
| `.venv/`          | Local virtual environment; not committed to Git |

The `pyproject.toml` and `uv.lock` files must be committed to the repository.

The `.venv` directory must never be committed.

### Installing the project environment

After cloning the repository:

```bash
uv sync --locked
```

This creates or updates the local virtual environment and installs the exact dependencies recorded in `uv.lock`.

The `--locked` option prevents uv from silently changing the lockfile.

### Running commands with uv

You do not have to activate the virtual environment manually.

Use `uv run`:

```bash
uv run python --version
uv run python manage.py check
uv run pytest
uv run ruff check .
```

This automatically runs commands inside the project's virtual environment.

If you prefer manual activation in Git Bash on Windows:

```bash
source .venv/Scripts/activate
```

On macOS or Linux:

```bash
source .venv/bin/activate
```

Deactivate when finished:

```bash
deactivate
```

### Managing dependencies

Only add dependencies when they are needed by the project.

To add a production dependency:

```bash
uv add package-name
```

To add a development dependency:

```bash
uv add --dev package-name
```

Examples:

```bash
uv add requests
uv add --dev pytest-cov
```

When a dependency is added or updated:

1. uv updates `pyproject.toml`.
2. uv updates `uv.lock`.
3. Commit both files together.
4. Explain the dependency change in the pull request.

To update dependencies deliberately:

```bash
uv lock --upgrade
uv sync --locked
```

Do not independently upgrade packages without coordinating with the team.

### Important dependency rule

**Do not use `pip install` to manage this project's dependencies.**

Use `uv add`, `uv remove`, `uv sync`, and `uv run` so that dependency changes remain recorded and reproducible.

---

## 6. Cloning the Repository

Each developer should clone the private repository onto their own computer.

```bash
git clone <REPOSITORY-URL>
cd todo-list-app
```

Replace `<REPOSITORY-URL>` with the actual repository URL.

Install the project environment:

```bash
uv sync --locked
```

Configure the local environment:

```bash
cp .env.example .env
```

Update `.env` using the local configuration and database credentials provided by the team.

Never commit `.env` or share production secrets in commits or pull requests.

### Starting the application

The exact local startup procedure will be maintained in:

[docs/development.md](docs/development.md)

The application will use Docker Compose for the local PostgreSQL database and Django for the application server.

---

## 7. Git Collaboration Workflow

We have four developers contributing to one shared repository.

We use a protected `main` branch and short-lived feature branches.

### Golden rule

**Nobody works directly on `main`.**

This applies to all four developers, including the repository owner.

### Branch structure

```text
main
 │
 ├── feature/user-registration
 ├── feature/login-logout
 ├── feature/create-todo-list
 ├── feature/task-management
 ├── fix/task-ownership
 └── docs/update-readme
```

`main` contains reviewed, tested, and integrated code.

Developers do their work on their own branches.

### Branch naming conventions

| Prefix      | Purpose           | Example                     |
| ----------- | ----------------- | --------------------------- |
| `feature/`  | New functionality | `feature/user-registration` |
| `fix/`      | Bug fixes         | `fix/task-ownership`        |
| `docs/`     | Documentation     | `docs/update-readme`        |
| `test/`     | Testing work      | `test/account-tests`        |
| `refactor/` | Code improvements | `refactor/task-services`    |
| `chore/`    | Maintenance       | `chore/update-dependencies` |

Use lowercase names and hyphens.

### Step 1: Update your local main branch

Before beginning new work:

```bash
git switch main
git pull origin main
```

### Step 2: Create a working branch

Example:

```bash
git switch -c feature/user-registration
```

Always create your branch from the latest `main`.

### Step 3: Work on your assigned task

Make changes only on your working branch.

Check your changes:

```bash
git status
git diff
```

Communicate with the team before changing shared models, settings, API contracts, or dependencies.

### Step 4: Commit your work

Use clear commit messages.

```bash
git add .
git commit -m "feat: implement user registration"
```

Other examples:

```bash
git commit -m "fix: enforce task ownership"
git commit -m "test: add authentication tests"
git commit -m "docs: update development guide"
```

We follow Conventional Commit-style prefixes:

- `feat:` — new functionality
- `fix:` — bug fixes
- `test:` — tests
- `docs:` — documentation
- `refactor:` — restructuring
- `chore:` — maintenance
- `style:` — formatting or styling changes

### Step 5: Push your branch

```bash
git push -u origin feature/user-registration
```

Use your actual branch name.

### Step 6: Open a pull request

On GitHub:

1. Open the repository.
2. Select **Pull requests**.
3. Select **New pull request**.
4. Set the base branch to `main`.
5. Select your working branch as the compare branch.
6. Write a descriptive title.
7. Explain the changes and testing performed.
8. Submit the pull request.

Example:

`feat: implement user registration`

### Step 7: Request an independent review

At least one other developer must review and approve your pull request.

The author cannot approve their own work.

Reviewers should check:

- Does the implementation satisfy the requirement?
- Is the code understandable and maintainable?
- Does it follow Architecture v1.0?
- Are security and data ownership handled correctly?
- Are relevant tests included?
- Does CI pass?
- Could the changes break existing functionality?

### Step 8: Address feedback

Make requested changes on the same branch.

```bash
git add .
git commit -m "fix: address registration review feedback"
git push
```

The existing pull request updates automatically.

New commits invalidate stale approvals when the relevant GitHub protection setting is enabled, so request another review where required.

### Step 9: Merge

A pull request may only be merged when:

- It has at least one independent approval.
- All required CI checks pass.
- Review conversations are resolved.
- There are no unresolved merge conflicts.

Use **Squash and merge**.

Delete the remote feature branch after merging.

---

## 8. Updating Your Branch

Other developers may merge work while you are working on your own branch.

To incorporate the latest changes:

```bash
git switch main
git pull origin main
```

Return to your working branch:

```bash
git switch feature/user-registration
```

Merge the latest main changes into your branch:

```bash
git merge main
```

Resolve any conflicts, run tests, and push:

```bash
git push
```

Do not force-push to `main`.

If a conflict involves another developer's changes, communicate with that developer before resolving it.

---

## 9. Main Branch Protection Policy

The repository is publicly accessible. GitHub Free supports branch protection for public repositories.

The `main` branch is protected by GitHub branch protection rules. These rules apply to all four developers, including the repository owner and administrators.

Direct pushes to `main` are prohibited. All changes must be submitted through pull requests.

### Active GitHub protection settings

| Protection                                          | Configuration |
| --------------------------------------------------- | ------------- |
| Require pull requests before merging                | Enabled       |
| Required approving reviews                          | At least 1    |
| Dismiss stale approvals                             | Enabled       |
| Require approval of the latest push by someone else | Enabled       |
| Require conversation resolution                     | Enabled       |
| Enforce protection for administrators               | Enabled       |
| Allow force pushes                                  | Disabled      |
| Allow branch deletion                               | Disabled      |

### Additional protections to configure

The following protections are not yet active and must be configured after the CI workflow is established:

- Require the CI status check to pass before merging.
- Require branches to be up to date before merging, once the CI workflow supports this requirement.

### Developer workflow

1. Update your local `main` branch.
2. Create a short-lived working branch.
3. Make and commit changes on that branch.
4. Push the branch to GitHub.
5. Open a pull request targeting `main`.
6. Request an approval from another developer.
7. Address review feedback.
8. Ensure all required checks pass.
9. Merge the pull request after approval.

### Example commands

```bash
git switch main
git pull origin main

git switch -c feature/your-feature-name

git add .
git commit -m "feat: describe your change"

git push -u origin feature/your-feature-name
```

After the pull request has been merged:

```bash
git switch main
git pull origin main
```

### Important rules

- Never push directly to `main`.
- Never force-push to `main`.
- Never delete the protected `main` branch.
- Do not approve your own pull request.
- Do not bypass the review requirements.
- Architectural changes must be discussed and approved before implementation.

The README documents the team's policy. GitHub branch protection is responsible for enforcing the applicable rules.

---

## 10. Team Coordination

We have four developers, so communication is important.

All developers must:

- Agree on task ownership before starting work.
- Use separate working branches.
- Avoid editing shared files simultaneously without coordination.
- Communicate before changing database models or API contracts.
- Keep pull requests focused and reasonably small.
- Review each other's work.
- Avoid overwriting another developer's changes.
- Update documentation when implementation decisions change.

Changes to the approved architecture must be discussed and documented before implementation.

---

## 11. Testing and Code Quality

Before opening a pull request, run the relevant checks.

Expected commands:

```bash
uv run ruff check .
uv run ruff format --check .
uv run pytest
```

The testing configuration will also support coverage reporting.

Tests must cover:

- Registration, login, logout, and session persistence.
- List creation, retrieval, updating, and deletion.
- Task creation, retrieval, updating, deletion, and completion.
- Open-task counts.
- Authentication requirements.
- Cross-user data isolation.
- Invalid input and relevant API error responses.

Do not merge code simply because it works on one developer's computer.

Automated tests and CI must provide evidence that the implementation works.

---

## 12. Security Rules

Every developer must follow these rules:

- Never commit passwords, API keys, database credentials, or secret keys.
- Never commit `.env`.
- Never disable CSRF protection to work around authentication problems.
- Never trust a user ID supplied by the frontend to determine data ownership.
- Always enforce permissions on the backend.
- Never expose another user's data in API responses.
- Use Django's built-in password hashing and authentication mechanisms.
- Report security issues to the team before merging a fix.

---

## 13. CI/CD and Deployment

### Continuous Integration

GitHub Actions will run on pushes and pull requests.

The CI workflow will:

1. Check out the repository.
2. Set up the pinned Python version and uv.
3. Install dependencies using the lockfile.
4. Run Ruff checks.
5. Start or connect to PostgreSQL.
6. Run Django checks.
7. Execute automated tests.
8. Verify that the production Docker image builds.

### Continuous Deployment

Render is the potential production hosting platform.

The intended production flow is:

1. Changes are reviewed and merged into `main`.
2. CI must pass.
3. The production application is built and deployed.
4. Database migrations are applied through a controlled release process.
5. A health check verifies the deployment.

The exact deployment configuration and operational instructions will be documented in:

[docs/deployment.md](docs/deployment.md)

Do not independently modify production configuration or run production migrations without coordinating with the team.

---

## 14. Project Documentation

| Document               | Responsibility                                  |
| ---------------------- | ----------------------------------------------- |
| `README.md`            | Developer onboarding and collaboration          |
| `docs/architecture.md` | Approved architecture and technical boundaries  |
| `docs/development.md`  | Local setup, database, and development commands |
| `docs/deployment.md`   | Render deployment and production operations     |

Documentation must be kept current as the implementation develops.

---

## 15. Final Team Agreement

We are four developers building and maintaining one shared application.

Every team member is responsible for code quality, security, testing, documentation, and collaboration.

Our most important rule is:

**No direct changes to `main`. Every contribution must go through a pull request, receive an independent review, and pass the required checks before merging.**

This applies to everyone, including the repository owner.

We are building this project as a team, and the repository must remain understandable, secure, maintainable, and easy for another developer to work with.
