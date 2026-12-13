# Image AutoML

An AI-powered, no-code image classification platform. The frozen planning baseline is [Master Project Blueprint 2.1](Project%20summary.pdf), dated 13 December 2026. This repository currently contains project instructions, agent configuration, and skills; the application has not been implemented or deployed.

## Approved stack

The blueprint specifies Next.js/TypeScript, FastAPI/Python 3.11, Supabase Auth/PostgreSQL, Celery/Valkey, PyTorch, Docker Compose/Caddy, and GitHub Actions. Feature scope and acceptance criteria are in the PDF.

## Codex setup

1. Open this directory as a trusted Codex project. Read [AGENTS.md](AGENTS.md) and the frozen blueprint before planning implementation.
2. Project-scoped agent definitions are in `.codex/agents/`; `.codex/config.toml` enables delegation. The main Codex thread coordinates them. Select only specialists needed for a task and assign distinct write paths.
3. The `security_qa` specialist is instructed to review without edits by default. Custom agent instructions do not enforce a separate read-only sandbox; use a read-only parent session when that guarantee is required.
4. See [project_initial_testing.md](project_initial_testing.md) for actual setup checks, verification limits, and blockers. Application setup commands will be added after implementation and prerequisite checks.

## Project skills

Codex's project discovery path is `.agents/skills/`. The two new skills there are `automated-ml-pipeline` for the description-to-classifier workflow and `feature-completion-check` for connected feature acceptance. Read [docs/skill_registry.md](docs/skill_registry.md) for the external skill audit, installed versions, licensing limits, script dependencies, and use decisions. Existing user-level skills remain available; no external skill was installed in this project. If the new skills do not appear, restart Codex.

The eight project agents consolidate the existing project configuration; no extra user-level project agents were found during this setup check. No cloud services, API keys, application dependencies, or spending are needed for this skill setup stage. Owner approval is required before installs, spending, destructive actions, commits, pushes, or deployment.
