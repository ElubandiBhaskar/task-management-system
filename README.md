# Task Management System

Plan your work and finish it: create tasks with a priority and a due date, move them through three statuses, find them with search and filters, and see where you stand on a dashboard.

**Stack (and nothing else):** Python · Django · REST API (plain Django JSON views) · MySQL · JavaScript · HTML/CSS

- No React, no Django REST Framework, no npm packages, no CSS framework.
- The pages are Django templates. Vanilla JavaScript (ES modules) loads the data from the JSON API.
- Login is a normal Django session (HttpOnly cookie) with CSRF protection.

## What it does

- **Accounts** – register, log in by email, log out, edit your name, change your password (other devices are signed out).
- **Private data** – every query starts from the logged-in user's own tasks. Someone else's task is a 404 (never 403), so ids can't be probed.
- **Tasks** – create, edit, delete. Each task has a title, description, **status** (To-do, In Progress, Completed), **priority** (Low, Medium, High) and an optional **due date**.
- **Completion tracking** – moving a task to Completed stamps `completed_at`; reopening clears the stamp. Completed tasks are never "overdue".
- **Search and filters** – search title and description (all words must match), filter by status and priority, show overdue only, hide completed, sort by newest / due date / priority / title, paginate. All of it lives in the URL, so refresh, the Back button and shared links work.
- **Dashboard** – totals, completion rate, open vs completed, tasks by status, open tasks by priority, overdue / due today / due in 7 days, and the next tasks coming up.
- **Instant checkboxes** – ticking a task updates the screen immediately, then confirms with the server and puts it back with an error message if the request fails.

## Layout

```
task-management-system/
├── manage.py
├── requirements.txt        Django, mysqlclient, python-dotenv, gunicorn
├── .env.example            copy to .env
├── docker-compose.yml      MySQL only (optional)
├── config/                 settings, root urls, wsgi/asgi
├── core/                   JSON helpers (@api, pagination, validation), login throttle
├── accounts/               email User model, auth API (register/login/logout/me/change-password)
├── tasks/                  Task model, forms (validation), queries (search/filter/order), JSON API, seed command
├── web/
│   ├── views.py, urls.py   the pages (guarded by login)
│   ├── templates/web/      HTML
│   └── static/
│       ├── css/styles.css
│       └── js/
│           ├── lib/        api.js, dom.js, ui.js, format.js, validate.js, util.js
│           └── pages/      one small module per page
├── jstests/                front-end unit tests (Node's built-in test runner)
├── scripts/smoke_test.py   end-to-end check against a running server
└── package.json            only so `npm test` works; no dependencies
```

## Running it

You need **Python 3.11+**, **MySQL 8** (or MariaDB 10.5+) and, for the JavaScript tests only, **Node 22+**.

### 1. Database

With Docker:

```bash
docker compose up -d db
```

Or in your own MySQL (as an admin user):

```sql
CREATE DATABASE taskmanager CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'taskmanager'@'localhost' IDENTIFIED BY 'taskmanager';
GRANT ALL PRIVILEGES ON *.* TO 'taskmanager'@'localhost';
```

(Django's test runner creates a temporary database, so the user needs rights beyond `taskmanager`. For a stricter setup grant `ALL ON taskmanager.*` and `ALL ON test_taskmanager.*`.)

### 2. Backend and pages

```bash
python -m venv .venv
source .venv/bin/activate            # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env                 # Windows: copy .env.example .env
python manage.py migrate
python manage.py seed_demo           # optional: demo@example.com / Demo-pass-2026!
python manage.py runserver
```

Open http://127.0.0.1:8000. `mysqlclient` needs the MySQL client headers to install: on Debian/Ubuntu `sudo apt install default-libmysqlclient-dev build-essential pkg-config`; on macOS `brew install mysql-client pkg-config`; on Windows a prebuilt wheel is normally used.

With `DJANGO_DEBUG=False` the app refuses to start unless `DJANGO_SECRET_KEY` is set. That is intentional.

## Tests

```bash
python manage.py test                         # 114 tests, run against MySQL
npm test                                      # 31 front-end unit tests (Node 22+, nothing to install)
python scripts/smoke_test.py http://127.0.0.1:8000   # 28 end-to-end checks against a running server
```

Backend tests cover: registration rules, login (identical error for wrong email and wrong password), sessions, logout, password change (revokes other sessions), the login throttle, CSRF, open-redirect protection, ownership isolation on every endpoint, validation, search / filters / ordering / pagination (including stable paging across rows with equal sort values and priority ranking), the `completed_at` rules, overdue logic, every number on the dashboard, and a check that the JavaScript choice lists match the model.

Front-end unit tests cover the API client (CSRF header, errors, 401 redirect, network failure, aborts), date maths and deadline wording, URL state, debounce, and the browser-side validation rules.

## API

All endpoints are under `/api/`, send and return JSON, and need a logged-in session (and the `X-CSRFToken` header on writes) unless noted. Errors look like `{"detail": "...", "errors": {"field": ["..."]}}`.

| Method | Path | Notes |
|---|---|---|
| POST | `/auth/register/` | public; body `first_name, last_name, email, password, password_confirm`; signs you in |
| POST | `/auth/login/` | public; body `email, password, next?`; returns `user` and a safe `next` |
| POST | `/auth/logout/` | 204 |
| GET / PATCH | `/auth/me/` | profile (names only are editable) |
| POST | `/auth/change-password/` | body `current_password, new_password, new_password_confirm` |
| GET / POST | `/tasks/` | `?search=` `?status=` and `?priority=` (both repeatable) `?overdue=true/false` `?due_after=` `?due_before=` `?ordering=` `?page=` `?page_size=` |
| GET / PATCH / PUT / DELETE | `/tasks/{id}/` | `PUT` behaves like `PATCH`: send only what changes |
| GET | `/stats/` | dashboard numbers |

`ordering` accepts `created_at`, `updated_at`, `due_date`, `priority`, `title`, `status`, each with an optional `-` prefix. Priority sorts by rank (High > Medium > Low), not alphabetically, and tasks with no due date always sort last.

Lists return `{count, page, page_size, total_pages, next, previous, results}`. `page_size` defaults to 10 (max 100); a page past the end is a 404.

Status codes: 200, 201, 204, 400 (validation), 401 (not logged in), 403 (missing CSRF token), 404, 405, 429 (too many login attempts).

## Design notes

- **Auth:** Django sessions. The session cookie is HttpOnly and SameSite=Lax, so page scripts can't read it. Changing the password invalidates every other session automatically. Login and register share a limit of 20 requests per minute per client (`AUTH_THROTTLE_LIMIT`).
- **Access control:** the task queryset is built from `request.user`, so there is no way to name another user's task. The owner is never read from the request body.
- **Overdue** means: has a due date before today, and is not Completed. "Today" is the server's date (UTC) for the API and the browser's date for the on-screen wording, so near midnight they can differ by a day.
- **Pagination stability:** list ordering always ends with `id` as a tie-breaker and puts empty values last (MySQL otherwise puts NULLs first on ascending order), so rows never repeat or vanish between pages.
- **XSS:** the JavaScript builds the page with `createElement` and `textContent` and never uses `innerHTML`, so a task title like `<img onerror=…>` is shown as text.
- **Login throttle:** counts live in Django's cache, which is per process by default. Behind several gunicorn workers, point `CACHES` at Memcached or Redis for a strict shared limit.

## Git and GitHub

This folder is ready to become a repository. `.gitignore` already excludes `.env`, virtual environments and collected static files.

```bash
git init -b main
git add .
git commit -m "Initial commit: task management system"

# create an empty repository on GitHub, then:
git remote add origin https://github.com/<your-username>/task-management-system.git
git push -u origin main
```

A simple workflow that works well for a project like this:

```bash
git switch -c feature/task-labels      # one branch per feature or fix
# ...edit, run the tests...
git add -p && git commit -m "Add labels to tasks"
git push -u origin feature/task-labels # then open a pull request on GitHub
```

Every push and pull request runs `.github/workflows/ci.yml`: backend tests against a real MySQL 8 service, a migration check (fails if a model change has no migration), and the front-end unit tests. Protect `main` in the repository settings and require the CI check to pass before merging.

## Production notes

- Set `DJANGO_DEBUG=False`, a real `DJANGO_SECRET_KEY`, `DJANGO_ALLOWED_HOSTS`, and `DJANGO_HTTPS=True` behind TLS. Add `CSRF_TRUSTED_ORIGINS=https://your.domain` if a proxy is in front.
- Run `python manage.py collectstatic` and serve `staticfiles/` at `/static/` from Nginx (Django does not serve static files when `DEBUG` is off). Run the app with `gunicorn config.wsgi`.
- `python manage.py check --deploy` reports two optional HSTS settings (`SECURE_HSTS_INCLUDE_SUBDOMAINS`, `SECURE_HSTS_PRELOAD`). They are left off on purpose because they affect every subdomain of your domain.
- `python manage.py createsuperuser` gives access to `/admin/`.
