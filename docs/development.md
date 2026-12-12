# Development guide

Use Python 3.11 or newer. Run the setup commands from the repository root.

## Windows PowerShell

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend/requirements.txt
```

If PowerShell blocks activation, run `.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt` and then `.\.venv\Scripts\fastapi.exe dev`.

## macOS and Linux

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements.txt
```

## Start the development server

The native server needs a database and SMTP settings. For a minimal native setup, use a local SQLite file and run Mailpit in Docker (the published SMTP port is only for local development).

```sh
docker run -d --name mailphish-dev-mailpit -p 127.0.0.1:1025:1025 -p 127.0.0.1:8026:8025 ghcr.io/axllent/mailpit:v1.33.1
```

In PowerShell, with the virtual environment active:

```powershell
$env:DATABASE_URL = "sqlite:///./backend/dev.sqlite3"
$env:SMTP_HOST = "127.0.0.1"
$env:SMTP_PORT = "1025"
$env:BASE_URL = "http://127.0.0.1:8000"
$env:ADMIN_EMAIL = "admin@example.com"
$env:ADMIN_PASSWORD = Read-Host "Choose an admin password (at least 12 characters)" -MaskInput
fastapi dev
```

In macOS/Linux:

```sh
export ADMIN_EMAIL=admin@example.com
read -rs -p 'Choose an admin password (at least 12 characters): ' ADMIN_PASSWORD
export ADMIN_PASSWORD
DATABASE_URL=sqlite:///./backend/dev.sqlite3 SMTP_HOST=127.0.0.1 SMTP_PORT=1025 BASE_URL=http://127.0.0.1:8000 fastapi dev
```

FastAPI starts on port 8000 and reloads when Python files change. Refresh the browser after editing HTML or JavaScript. Press Ctrl+C to stop the server.

The development inbox is at <http://127.0.0.1:8026/>. Stop it with `docker stop mailphish-dev-mailpit`; reuse it later with `docker start mailphish-dev-mailpit`. Do not commit `backend/dev.sqlite3`. To use PostgreSQL instead, set `DATABASE_URL` to your running server's `postgresql+psycopg://...` URL. The default URL expects PostgreSQL on localhost:5432; Compose does not publish that database port to the host. Native development reads process environment variables, not a local `.env` file automatically.

## Regression tests

With dependencies installed and the virtual environment active:

```sh
python -m unittest discover -s tests -v
```

Tests use a temporary SQLite database, provision a test admin, and replace SMTP calls. They cover partial send failures, retrying only unsent recipients, unique clickers, ignored unsent/unknown tokens, legacy unsent clicks, scenario redirects, persistence, login/logout, session expiry, credential rotation, cookie flags, origin checks, and login throttling. For actual PostgreSQL and SMTP delivery, follow the complete demo in the [README](../README.md).

## How the frontend connects

1. Open [the local frontend](http://127.0.0.1:8000/). FastAPI serves `frontend/src/index.html` and its JavaScript using `StaticFiles`.
2. `frontend/src/app.js` calls `GET /api/auth/me` and shows the login page or the campaign views. The relative URLs use the same host and port as the page.
3. Campaign views call `/api/v1/campaigns`; the educational page loads scenario details from `/api/v1/debrief`. `GET /api/health` replies with `{"status":"ok"}` for health checks. Try the endpoints in [Swagger UI](http://127.0.0.1:8000/docs).

[`pyproject.toml`](../pyproject.toml) configures `backend.app.main:app` as the FastAPI CLI entry point. It refers to the `app` object in `backend/app/main.py`. Register new routes under `/api/` before the frontend mount. As the API grows, move related routes to `backend/app/routers/` and register them with `app.include_router()` before the mount. The starter uses plain HTML and JavaScript so the team can choose a frontend framework later.

- [FastAPI application layout and routers](https://fastapi.tiangolo.com/tutorial/bigger-applications/)
- [Serving static files with FastAPI](https://fastapi.tiangolo.com/tutorial/static-files/)
- [FastAPI CLI](https://fastapi.tiangolo.com/fastapi-cli/)
- [Email template conventions](../templates/emails/README.md)
