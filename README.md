# CLASVIORA AI

An AI-powered, no-code image classification platform. The frozen planning baseline is [Master Project Blueprint 2.1](Project%20summary.pdf), dated 13 December 2026. The public Next.js website is in development; the training platform is not implemented or deployed.

## Approved stack

The blueprint specifies Next.js/TypeScript, FastAPI/Python 3.11, Supabase Auth/PostgreSQL, Celery/Valkey, PyTorch, Docker Compose/Caddy, and GitHub Actions. Feature scope and acceptance criteria are in the PDF.

## Public website setup

Prerequisite: Node.js 20.9 or newer and npm. From the repository root:

```powershell
npm install
npm run dev
```

Open `http://localhost:3000`. The public site lives in `apps/web`. Run `npm run lint`, `npm run typecheck`, `npm run test`, and `npm run build` from the root for frontend checks. On this managed Windows environment, npm scripts needed `--script-shell=powershell`, for example `npm run test --script-shell=powershell`.

For browser tests, first build and start the site in one terminal, then run the test in another:

```powershell
npm run build --script-shell=powershell
npm run start --workspace apps/web --script-shell=powershell
npm run test:e2e --script-shell=powershell
```

The browser test uses installed Chrome and saves ignored screenshots under `apps/web/test-results/`. The guest demo is browser-only and does not train or save a model. Account code is present but requires owner Supabase configuration and live-flow verification. The PWA currently provides a public-route offline shell and an authenticated in-app notifications inbox. Push/email delivery and automatic event generation remain unavailable. Contact uses direct `mailto:`/`tel:` links; the video frame remains reserved until a source is supplied; chatbot and ML backend connectivity remain future work. The VIORA companion is integrated as a local UI feature. Legal pages are implementation drafts for owner review.

The current public-site scope supersedes the earlier guest-demo note above: the public site now retains only two independently configured video-only sections, both black until the owner supplies sources. No interactive or simulated public demonstration remains.

## Authentication setup and limits

See [docs/auth_contract.md](docs/auth_contract.md) for the trust boundaries. Copy `apps/web/.env.example` to ignored `apps/web/.env.local`, then supply a real Supabase project URL, publishable key, canonical site origin, a random server-only recovery signing secret of at least 32 characters, and the server-only FastAPI URL. Blank values keep auth disabled. Restart or rebuild Next.js after changing `NEXT_PUBLIC_*` values. Never put a service role key in the browser or commit secrets.

The public site includes the owner-supplied VIORA 3D robot companion. It loads `apps/web/public/robot/viora.glb`, uses local-only visibility and reduced-motion preferences, and reacts to page navigation and recorded processing status events. Its current dock is intentionally fixed to avoid controls and chatbot overlap. Advanced roaming, tips, and account-synced preferences remain pending.

In the Supabase project, enable email confirmation and asymmetric JWT signing keys. Set the Auth Site URL to the canonical site origin and allow the exact `/auth/callback` return path (including its intended query parameters). Configure the Confirm signup and Reset password email templates for SSR token-hash links, respectively:

```html
<a href="{{ .SiteURL }}/auth/callback?token_hash={{ .TokenHash }}&type=email">Confirm email</a>
<a href="{{ .SiteURL }}/auth/callback?token_hash={{ .TokenHash }}&type=recovery">Reset password</a>
```

Recovery deliberately requires a verified `recovery` token hash; adding `type=recovery` to an OAuth code cannot open the reset form. Email confirmation returns to a signed success screen; an already authenticated session may continue internally to the dashboard, while a cross-browser confirmation link offers login without silently signing the recipient into another account. Google sign-in uses Supabase's Google provider with no extra requested scopes; the owner must configure and test its consent and redirect settings. Supabase Auth handles passwords, email delivery, rate limits, and session revocation. Global sign-out after password reset revokes refresh tokens; already issued access tokens remain valid until expiry.

The API uses Python 3.11 as the blueprint baseline. Local checks used available Python 3.12 because 3.11 was absent. After approval for package installation, create an ignored virtual environment and install the pinned API dependencies:

```powershell
python -m venv apps/api/.venv
& 'apps/api/.venv/Scripts/python.exe' -m pip install -e 'apps/api[test]'
```

Set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_JWT_AUDIENCE`, `API_ALLOWED_HOSTS`, and `DATABASE_URL` from `apps/api/.env.example` in the ignored `apps/api/.env` for local development or through a secret manager/process environment in production. The API now loads the local `.env` fallback without overriding explicit process variables; production should still inject secrets through the runtime environment. `API_ALLOWED_HOSTS` must list the exact deployed hostnames; its default permits only local testing. The API requires a dedicated database login that can assume the migration's SELECT-only `image_automl_api` role. Dashboard profile and preference edits also require membership in the bounded `image_automl_api_write` role from the second migration. After creating the login, grant both existing roles with `SET TRUE` and without `ADMIN OPTION`: `GRANT image_automl_api TO clasviora_runtime WITH SET TRUE;` and `GRANT image_automl_api_write TO clasviora_runtime WITH SET TRUE;`. It cannot use a service role key or a migration/admin connection at runtime. Start locally with:

Gemini analysis is backend-only. Set `GEMINI_API_KEY`, `GEMINI_MODEL`, and `GEMINI_FREE_TIER_CONFIRMED=true` only in the ignored API environment or a secret manager; never expose the key to Next.js, the browser, logs or API responses. The verified local model is `gemini-3.5-flash-lite`, selected for stable Flash-Lite performance, structured-output support and free API-tier availability. The adapter validates the key format, uses bounded timeouts/retries for normal operation, and validates every response against the server-side Pydantic schema. See [Google's model documentation](https://aistudio.google.com/docs/models/gemini-3.5-flash-lite) and [structured-output documentation](https://aistudio.google.com/docs/structured-output) for the current provider contract.

```powershell
& 'apps/api/.venv/Scripts/python.exe' -m uvicorn app.main:app --app-dir apps/api --host 127.0.0.1 --port 8000
```

### Local Valkey and disposable PostgreSQL

Module 07A provides a separate local-only service stack in `infra/docker-compose.local.yml`. It uses the official pinned images `valkey/valkey:8.1.13-alpine` and `postgres:17.12-alpine3.25`, with Docker-managed named volumes on the relocated D: Docker data store. Valkey binds only to `127.0.0.1:6380` because a native local Redis process already occupies port 6379; PostgreSQL binds only to `127.0.0.1:5433`. Both services have `restart: "no"`, health checks, and bounded memory (`256 MB` Valkey, `512 MB` PostgreSQL). The local credentials are generated in the ignored `infra/local/.env.local`; `apps/api/.env` contains only the local `VALKEY_URL`, `TEST_DATABASE_URL`, and `TEST_DATABASE_ADMIN_URL` overrides. These values must never point to hosted Supabase.

Start and stop the services with:

```powershell
& docker compose --env-file infra/local/.env.local -f infra/docker-compose.local.yml up -d
& docker compose --env-file infra/local/.env.local -f infra/docker-compose.local.yml ps
& docker compose --env-file infra/local/.env.local -f infra/docker-compose.local.yml down
```

The `down` command preserves the named Valkey and PostgreSQL volumes. Before running local migrations, verify that `TEST_DATABASE_URL` resolves to `127.0.0.1:5433/clasviora_test` and explicitly set `MIGRATION_DATABASE_URL` to the same disposable URL for the command. Never replace the runtime `DATABASE_URL` or hosted `MIGRATION_DATABASE_URL` in the ignored environment. Start the worker only with its dedicated restricted `WORKER_DATABASE_URL` identity and an authenticated Valkey URL. Never use the API or migration database identity for worker connections.

The Alembic migration is the authority for `profiles`, `user_roles`, the signup trigger, grants, and RLS. Apply it to a configured Supabase database only after owner approval and a backup:

```powershell
& 'apps/api/.venv/Scripts/alembic.exe' -c apps/api/alembic.ini upgrade head
```

Unit checks: `npm run test --script-shell=powershell` and `& 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_auth.py apps/api/tests/test_profile.py -q`. Production browser checks use the build/start/test:e2e commands above. `apps/api/tests/postgres_bootstrap.sql` and `postgres_rls.sql` are for an isolated disposable Postgres instance, not a live Supabase project. Live signup email, resend, recovery, Google OAuth, session refresh/revocation, and provider-backed two-user denial remain release gates until the owner configures services and test accounts.

## Dashboard and project contract (Module 05 foundation)

The second Alembic migration creates owner-scoped `projects`, `project_classes`, and `user_preferences` with RLS, foreign keys and indexes. It does not create projects or train models. `GET /api/v1/dashboard/summary`, `GET /api/v1/projects`, `GET /api/v1/projects/{id}`, `GET/PATCH /api/v1/profile`, and `GET/PUT/PATCH /api/v1/preferences` require a verified Supabase access token. Field-specific preference PATCH avoids overwriting another setting during a concurrent edit. The browser calls these APIs through a same-origin Next.js route under `/dashboard/api/`; bearer tokens and `API_BASE_URL` remain server-side. Project/model progress and architecture fields stay unavailable until authoritative job/model records exist. Create Project, AI Assistant, notification delivery, deletion and admin tools display pending states.

The dashboard source uses the blueprint-approved `@tanstack/react-query@5.108.7`, installed after owner approval. Rename uses `PATCH /api/v1/projects/{id}/rename` with `name` and `expected_revision`; deletion uses `DELETE /api/v1/projects/{id}?expected_revision=...` with the exact `X-Confirm-Project-Name` header. Both paths remain owner-scoped and revision-protected, and the web client invalidates project and summary queries after successful mutations. Module 06 now provides a four-step server-draft wizard at `/dashboard/projects/new`: project/classes, Gemini analysis and confirmation, architecture selection, and review/submission. Project names are 3–80 characters, class descriptions are 20–500 characters, and 2–5 classes are accepted. The API remains authoritative, maps frontend IDs to the five canonical architecture labels, and requires a current confirmed analysis plus at least one architecture before processing admission. Worker-unavailable responses preserve the draft and create no fake job. Typecheck and lint are recorded in `project_initial_testing.md`; authenticated hosted-service checks remain owner configuration gates. The admin page currently exposes only database-backed aggregate counts through a server- and database-authorized read-only endpoint. User management, host/worker telemetry, provider usage, and audit logs are unavailable until their services and APIs are implemented.

Processing now has durable `processing_jobs` and `processing_events` records, owner-scoped API endpoints, idempotency, cancellation/retry transitions, a long-lived SSE stream with polling fallback, and a responsive status panel. Celery/Valkey integration is fail-closed until the owner approves installation of the pinned worker extra (`celery==5.6.0`, `redis==7.1.0`) and provides `VALKEY_URL`; no in-process fallback is used.

The ML registry defines the five approved torchvision architectures and safe training/checkpoint contracts. The approved CPU ML environment includes Torch 2.9.1, Torchvision 0.24.1, OpenCV headless 5.1.0.95, ImageHash 5.0.3, Pandas 3.1.2, OpenCLIP 4.3.0 and scikit-learn 1.10.0. The MobileNetV3-Large and ResNet50 default weights were loaded for checks. A real, bounded local Cat-vs-Dog training and held-out evaluation run is now recorded below; it is smoke-run evidence, not a production benchmark.

Authenticated model detail is available at `/dashboard/projects/{projectId}/models/{architecture}/{runId}` when an evaluation exists. It shows only stored metrics, confusion data, class metrics, aggregate dataset statistics, per-epoch training and validation history (including validation macro F1 when recorded), technical metadata, and artifact availability; raw images and downloads remain unavailable.

The export/report API routes are registered and optional `onnx`, `onnxruntime`, and `reportlab` packages are installed in the local API environment. The model dashboard now exposes an **Export Model** dialog that requests an owner-scoped ZIP containing verified PyTorch and ONNX artifacts, class mapping, preprocessing, metadata, inference helper, requirements, licenses, and README. The worker fails the complete-package export if either model format is unavailable. A focused test verifies package sidecars and class names; the live database/worker download integration test remains opt-in.

The playground API accepts one raw JPEG or PNG image body (maximum 10 MB) at `POST /api/v1/projects/{projectId}/models/{architecture}/{runId}/predict`, with a verified Bearer session. It reads only an owned, ready, unexpired ONNX artifact and stores prediction scores and optional five-star feedback, never the uploaded image. `MODEL_STORAGE_ROOT` must point to the private artifact directory; stored artifact paths are resolved within it and checked against recorded size and SHA-256 before inference. Feedback goes to `POST /api/v1/predictions/{predictionId}/feedback`. The 0.70 low-confidence warning is a heuristic, not calibrated certainty. Migration `20261218_0008` adds private prediction and feedback records with RLS. A local MobileNetV3-Large trained artifact is available for the recorded run below. Live user inference and a general export/download flow remain unverified.

The disposable local database checks use `apps/api/tests/postgres_bootstrap.sql`, `postgres_rls.sql`, and `postgres_projects_rls.sql` in that order after `alembic upgrade head`. The two-user API/Postgres tests are `test_profile_postgres.py` before the new SQL fixture changes a seeded name, then `test_dashboard_postgres.py` with an API login granted only the read and bounded-write roles. Hosted Supabase migrations and live account flows still require owner configuration and approval. See [project_initial_testing.md](project_initial_testing.md) for exact observed results and blockers.

The latest local security correction is migration `20261218_0012_status_transition_guard.py`. It removes lifecycle fields from project list/summary queries, preserves them for project detail, and enforces database-level project status transitions: the API writer may admit only draft/failed/cancelled projects to `queued`, while the restricted worker may perform the approved processing transitions. The disposable wizard fixture covers valid admission, worker transitions, invalid-transition denial and cross-owner isolation. Apply the migration only to an approved target database; hosted verification remains separate.

## Codex setup

1. Open this directory as a trusted Codex project. Read [AGENTS.md](AGENTS.md) and the frozen blueprint before planning implementation.
2. Project-scoped agent definitions are in `.codex/agents/`; `.codex/config.toml` enables delegation. The main Codex thread coordinates them. Select only specialists needed for a task and assign distinct write paths. Delegation is capped at two simultaneous sub-agents; use the main thread for straightforward work.
3. The `security_qa` specialist is instructed to review without edits by default. Custom agent instructions do not enforce a separate read-only sandbox; use a read-only parent session when that guarantee is required. Role text cannot authorize destructive actions; the parent sandbox and approval policy are the enforceable controls.
4. See [project_initial_testing.md](project_initial_testing.md) for actual setup checks, test results, verification limits, and blockers.

## Project skills

Codex's project discovery path is `.agents/skills/`. The two project-local skills are `automated-ml-pipeline` for the description-to-classifier workflow and `feature-completion-check` for connected feature acceptance. Read [docs/skill_registry.md](docs/skill_registry.md) for the external skill audit, installed versions, licensing limits, script dependencies, agent mapping, and runtime verification. Existing user-level skills remain available; no external skill was installed or updated in this project. If the project-local skills do not appear, restart Codex.

The eight project agents consolidate the existing project configuration; no extra user-level project agents were found during the setup check. No cloud services, API keys, spending, or deployment were used for the public-site or auth code work. Owner approval is required before future installs, spending, destructive actions, commits, pushes, or deployment.

## Owner inputs before launch

Confirm product branding, contact details and a delivery channel, legal notices, and the later demo video. Configure Supabase Auth/Postgres, confirmation email delivery, asymmetric JWT keys, Google OAuth, exact redirects, and least-privilege database credentials; provide two test accounts. The site labels unavailable or draft content accordingly.
Module 07A now includes a profile-gated Linux worker in infra/worker.Dockerfile and infra/docker-compose.local.yml. It uses the pinned Python 3.12.14 CPU-only Torch/Torchvision pair, Celery/Redis and the approved ML dependencies, runs as UID 10001 with concurrency 1, a 2-CPU limit and a 1.5 GiB memory limit, and publishes no ports. Start it only with explicit local WORKER_DATABASE_URL and WORKER_VALKEY_URL values; the database URL must use the restricted runtime identity, never migration credentials. The worker_diagnostic task only probes private storage and CPU capability; it does not create or modify projects.

Private worker storage is rooted at CLASVIORA_STORAGE_ROOT and separated into temporary files, datasets, manifests, OpenCLIP weights and artifacts. The local default layout is ignored under .local/clasviora-storage; project and job paths are UUID-scoped, traversal is rejected, temporary probes are removed, and quotas are documented in the storage module. No dataset collection, model training or OpenCLIP weight download is enabled by this change.
Module 07 now includes read-only Wikimedia Commons and Openverse discovery adapters plus bounded private retrieval in apps/api/app/data/providers.py and apps/api/app/data/retrieval.py. Adapters cap pagination, retry only bounded transient failures, preserve source/creator/license/attribution/provider snapshots, and keep automated CC BY collection in review. Retrieval enforces HTTPS, public-address resolution, per-hop redirect validation, size/MIME/signature checks, Pillow corruption and pixel limits, SHA-256, UUID-scoped private paths and cleanup. No live provider collection or public dataset endpoint is enabled.
The first bounded Cat-vs-Dog collection demonstration is recorded in the private manifest under .local/clasviora-storage/manifests. It collected only verified CC0 images, performed OpenCLIP filtering, duplicate checks and group-aware splitting, and did not create hosted project records. The collection script preserves the approved request/download caps and records shortfalls instead of padding results.

The reusable dataset-preparation engine is now in `apps/api/app/data/pipeline.py` and is invoked by the durable Celery processing task. It accepts project-scoped classes, keeps request/download budgets persistent across retries, validates licenses and images, removes duplicates, applies OpenCLIP relevance, creates isolated splits and writes private manifests. The dashboard renders the persisted eight-stage job state, counters, class counts, split counts and terminal failures through polling/SSE. The worker must receive a dedicated `WORKER_DATABASE_URL` that can assume the restricted `image_automl_worker` role; it must never use migration credentials. Migration `20261218_0013_dataset_preparation.py` is still owner-approval-gated for hosted and disposable application. No training is started or claimed by dataset preparation.

The disposable connected integration run applied local migrations through `20261218_0015`, provisioned a restricted worker login, and executed the real Celery task against the existing private Cat/Dog fixture without provider requests. It persisted 20 accepted images, 10 per class, 16/2/2 group-aware splits, durable stage events, metrics and a private manifest with all checksums matching. Duplicate delivery, controlled failure, cancellation and worker/project binding checks passed. Hosted migrations and hosted worker provisioning remain approval-gated; the connected fixture path does not constitute hosted verification or training readiness.

The user initially requested two accepted images per class. The approved train/validation/test workflow requires at least three independent images per class, so that target cannot reach training. For the end-to-end local smoke run recorded below, the bounded target was set to 10 accepted images per class. This does not establish production-scale data sufficiency.

Hosted read-only preflight found the configured Supabase database at migration `20261218_0011`, with one Auth user/profile and no application projects or processing jobs. The API runtime role is already separated and bounded. Before applying migrations `0012–0015`, preserve the existing `deleted_at` tombstone conditions in the project policies; the current `0012` source requires that correction. Hosted backup availability depends on the Supabase plan and must be confirmed in Database > Backups. No hosted migration, role provisioning or project mutation has been performed.

### Module 07 migration-security readiness

The local disposable database is verified through Alembic `20261218_0016`, including tombstone-aware worker RLS and an explicitly restricted worker role. Hosted Supabase remains at `20261218_0011` pending owner approval for an encrypted logical backup, migrations `0012-0016`, and dedicated worker-role provisioning. The D: backup volume currently cannot provide encryption, so no unprotected hosted dump is retained.

No trusted 7-Zip installation is present locally. AES-256 encrypted backup creation is awaiting explicit approval to install the official stable 7-Zip release after authenticity verification. A fresh disposable database has now also been migrated through `0016` from an empty starting point.

The owner-approved 7-Zip 26.06 x64 installation was verified against the official release digest. The first interactive encrypted-backup attempt did not create an archive; temporary plaintext artifacts were removed. Hosted migration remains blocked until an encrypted backup is successfully retained and verified.

### Pipeline settings

Owner-adjustable collection, data-quality, split, training, and benchmark defaults are centralized in `apps/api/app/core/pipeline_settings.py`. For example, change `TARGET_IMAGES_PER_CLASS` there to set the target for new runs; the worker and analysis prompt use that setting, and the wizard displays the target returned by the API. Keep credentials and deployment-specific URLs in environment configuration (`.env` locally or a secret manager in production), not in this source file. Keep visual design tokens in `apps/web/src/app/variables.css`.


## Local end-to-end smoke model run (2026-12-26)

The signed-in local site completed a real Cat-vs-Dog project through Gemini analysis, licensed image collection, OpenCLIP filtering, group-aware splitting, MobileNetV3-Large transfer learning, held-out evaluation and export. The accepted dataset contains 10 Cat and 10 Dog images, all marked CC0 in the private manifest; two candidates were rejected as irrelevant or borderline. The saved split is 14 training, 2 validation and 4 test images. Test accuracy was 1.000 (4 correct, 0 incorrect), with 62.77 ms measured latency; these four test examples are too few to support production-generalization claims. The run produced a 16.2 MB ONNX artifact and PyTorch artifacts. The focused run record, exact checks and local-only limitations are in [project_initial_testing.md](project_initial_testing.md).

For the Windows local worker, set `CLASVIORA_STORAGE_ROOT` to an absolute private directory (the local run used `D:\ClasvioraData`) in the ignored `apps/api/.env`, alongside the dedicated `WORKER_DATABASE_URL`, authenticated `VALKEY_URL`, and selected architecture weights. Do not put these values or checkpoint files in source control. The processing proxy now preserves long-lived SSE responses and the page refetches durable state when a stream closes. The results route also refetches on mount/focus and polls briefly for evaluation completion. A legacy run with no persisted validation F1 history displays that graph as unavailable; new training histories record validation macro F1 per epoch.
