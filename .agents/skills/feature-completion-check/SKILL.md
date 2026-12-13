---
name: feature-completion-check
description: Verify whether an Image AutoML feature is complete across its required UI, API, database, jobs, tests, and security review. Use before reporting a feature complete or asking the owner to approve its next stage.
metadata:
  version: "1.0.0"
---

# Feature completion check

Read `AGENTS.md` and the frozen `Project summary.pdf`. Identify the feature's actual acceptance criteria and distinguish requirements, implemented behavior, and unresolved decisions. Scope only the layers the feature needs, but connect frontend, backend, database, and worker contracts where applicable. Use only the relevant existing specialists and assign non-overlapping write paths.

1. Inspect existing code, data model, tooling, accounts, and current Git state. Write a bounded contract for inputs, outputs, status, errors, ownership, and persistence before integrating layers. Keep code modular and typed; comment non-obvious security or data decisions.
2. Check validation at every trust boundary, least-privilege credentials, authenticated ownership and role checks, RLS where applicable, private artifacts, safe errors, retention, and failure cleanup. Use current [FastAPI dependency](https://fastapi.tiangolo.com/reference/dependencies/), [error-handling](https://fastapi.tiangolo.com/tutorial/handling-errors/), and [Docker Compose secrets](https://docs.docker.com/compose/how-tos/use-secrets/) guidance for relevant implementations.
3. Confirm accessible responsive UI, keyboard and screen-reader behavior, reduced motion, and real loading, empty, error, and offline states where required. Show only actual status and metrics; label demo data.
4. Test components and contracts in isolation, then the connected feature and failure paths. Record exact commands, outcomes, limitations, and changed files in `project_initial_testing.md`. Keep final, pre-deployment, and post-deployment records separate when reached.
5. Obtain independent Security and QA review, read-only by default. Fix actionable findings and rerun affected checks. Report what remains unverified. Update essential setup instructions in `README.md`.

Stop before spending, destructive actions, installs, commits, pushes, or deployment without owner approval. Present a concrete reviewable result and required owner actions, then wait for the next prompt.
