# Image AutoML

Image AutoML is a monorepo for creating, evaluating, and exporting image
machine-learning models. The product is split into a Next.js web application,
a FastAPI API, and an optional Celery worker for long-running processing and
export jobs.

## Repository layout

- `apps/web` — Next.js frontend and browser-facing authentication flows.
- `apps/api` — FastAPI application, database migrations, ML workflows, and
  API tests.
- `infra` — local Valkey/PostgreSQL services and the worker image.
- `scripts` — repository maintenance scripts.
- `security-reports` — generated security and compliance artifacts.

## Prerequisites

- Node.js 20.9 or newer and npm.
- Python 3.11–3.12 for the API.
- PostgreSQL for a connected API environment.
- Supabase project credentials for authentication.
- Docker Desktop if you want to run the local Valkey/PostgreSQL services or
  the worker.

## Quick start: web application

From the repository root:

```powershell
npm install
Copy-Item apps/web/.env.example apps/web/.env.local
npm run dev
```

The web app starts at `http://127.0.0.1:3000`. Fill in the Supabase and API
values in `apps/web/.env.local` before using authentication or API-backed
pages. The example file contains the complete list of browser-safe and
server-only web settings.

## Run the API

Create an API environment and install its dependencies:

```powershell
Set-Location apps/api
py -3.12 -m venv .venv
& .venv/Scripts/Activate.ps1
python -m pip install -e ".[test]"
Copy-Item .env.example .env
```

Set at least `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, and
`DATABASE_URL` in `apps/api/.env`. Apply migrations and start FastAPI:

```powershell
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```

The API health check is available at `http://127.0.0.1:8000/health`.

## Optional local services and worker

The Compose file provides disposable local PostgreSQL and Valkey services.
Configure `infra/local/.env.local` with the values expected by
`infra/docker-compose.local.yml`, then run:

```powershell
docker compose -f infra/docker-compose.local.yml up -d postgres valkey
docker compose -f infra/docker-compose.local.yml --profile worker up --build worker
```

The worker requires separate `WORKER_DATABASE_URL` and `WORKER_VALKEY_URL`
credentials. Keep worker storage outside the public web root and do not reuse
the API database identity for worker access.

## Quality checks

From the repository root:

```powershell
npm run lint
npm run typecheck
npm run test
npm run build
```

For API tests, activate the API virtual environment and run:

```powershell
Set-Location apps/api
python -m pytest -q
```

Database-backed tests are skipped unless their disposable test database
variables are configured. Browser tests additionally require a running web
server and Playwright-compatible browser binaries.

## Security and operations

Never commit `.env` files, private keys, service-role credentials, or model
provider API keys. Use the `.env.example` files as templates and keep
server-only values out of `NEXT_PUBLIC_*` variables.

Additional operational and security notes are available in
`MANUAL_ACTIONS_REQUIRED.md`, `SECURITY_FINAL_REPORT.md`, and the
`security-reports/` directory.
