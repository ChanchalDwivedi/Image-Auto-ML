# Image AutoML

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

The browser test uses installed Chrome and saves ignored screenshots under `apps/web/test-results/`. The guest demo is browser-only and does not train or save a model. Authentication, contact delivery, video, robot, chatbot, PWA, and the ML backend remain future work; the site labels illustrative or pending content accordingly. Legal pages are drafts for owner review.

## Codex setup

1. Open this directory as a trusted Codex project. Read [AGENTS.md](AGENTS.md) and the frozen blueprint before planning implementation.
2. Project-scoped agent definitions are in `.codex/agents/`; `.codex/config.toml` enables delegation. The main Codex thread coordinates them. Select only specialists needed for a task and assign distinct write paths.
3. The `security_qa` specialist is instructed to review without edits by default. Custom agent instructions do not enforce a separate read-only sandbox; use a read-only parent session when that guarantee is required.
4. See [project_initial_testing.md](project_initial_testing.md) for actual setup checks, test results, verification limits, and blockers.

## Project skills

Codex's project discovery path is `.agents/skills/`. The two new skills there are `automated-ml-pipeline` for the description-to-classifier workflow and `feature-completion-check` for connected feature acceptance. Read [docs/skill_registry.md](docs/skill_registry.md) for the external skill audit, installed versions, licensing limits, script dependencies, and use decisions. Existing user-level skills remain available; no external skill was installed in this project. If the new skills do not appear, restart Codex.

The eight project agents consolidate the existing project configuration; no extra user-level project agents were found during the setup check. No cloud services, API keys, spending, or deployment were used for the public-site work. Owner approval is required before future installs, spending, destructive actions, commits, pushes, or deployment.

## Owner inputs before launch

Confirm product branding, contact details and a delivery channel, legal notices, and the later demo video. The site's current placeholder controls and draft pages identify these as pending.
