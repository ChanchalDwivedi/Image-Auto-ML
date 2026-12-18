# Project instructions

## Source of truth and scope

- Read `Project summary.pdf` (Master Project Blueprint 2.1) before planning or changing product behavior. It is the frozen requirements baseline. Record unresolved choices and test findings separately; do not silently change the blueprint.
- The main Codex thread coordinates work. The eight project agents under `.codex/agents/` are specialists, not additional main agents. Delegate only agents needed for the current task and give each a bounded deliverable and distinct file ownership. Do not let concurrent agents edit the same files.
- Use the main thread for straightforward work. Delegate only when specialist value is material; never run more than two sub-agents simultaneously. Give each delegate a focused prompt, relevant paths, a non-overlapping write scope, and an explicit no-install/no-commit/no-push/no-deploy boundary. Integrate only after individual checks pass.
- Before implementation, inspect the existing code and prerequisites. Do not claim planned features, benchmarks, deployment, or tests as completed.

## Engineering workflow

- Use the blueprint's approved stack and monorepo boundaries. Add no unapproved product features or dependencies.
- Implement the connected frontend, backend, database, worker, and ML contracts where a feature needs them. Keep modules small and typed; use meaningful comments for non-obvious decisions, especially security and data handling.
- Validate input at each trust boundary. Enforce authentication, project ownership, role checks, RLS, least-privilege credentials, safe errors, private artifacts, and retention. Never put secrets, user files, datasets, or model binaries in source control.
- Build accessible responsive UI with keyboard operation, visible focus, reduced motion, and real loading, empty, and error states. Show only actual metrics and progress; label demo data.
- Test components and contracts before integration, then test the connected feature and failure paths. Ask Security and QA for an independent read-only review by default. Fix findings and rerun affected tests.
- Record exact commands, observed results, blockers, and changed files in `project_initial_testing.md`. Maintain `README.md` setup instructions. Keep final, pre-deployment, and post-deployment test records separate when those stages exist.

## Delegation and approvals

- Give specialists read access to cross-cutting context but explicitly assign non-overlapping write paths per task. Integrate changes in the main thread only after contracts and individual checks pass.
- Security and QA reviews without editing by default. Its TOML instructions are a behavioral guard, not a separate sandbox; run the parent session read-only if a hard technical guarantee is required.
- Project TOML instructions are not a hard permission boundary. The parent session must choose the sandbox and approval policy. Run `security_qa` from a read-only parent for hard read-only review; use workspace-write only for explicitly approved implementation work. Never rely on role text to authorize destructive actions.
- Every specialist must return: completed deliverable, modified files (or explicitly none), exact commands and observed results, tests, blockers, unresolved risks, and recommendations. The main thread owns coordination, integration, final verification, and the final report.
- Owner approval is required before spending, destructive actions, installations, commits, pushes, and deployment. Finish reversible preparation and present the concrete result before requesting approval.
- Stop after the current prompt's approved work and report completion, remaining work, owner actions, and blockers. Do not begin the next prompt's work without approval.
