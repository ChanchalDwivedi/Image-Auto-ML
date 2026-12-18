# Initial testing record

Date: 13 December 2026 (Asia/Calcutta). Scope: project instructions and Codex agent configuration only. Final, pre-deployment, and post-deployment tests are separate future records.

## Baseline inspection

| Check/command | Observed result |
| --- | --- |
| `Get-ChildItem -Force` in workspace | Only `Project summary.pdf` existed initially (67,582 bytes). No application code, Git repository, AGENTS.md, README, or prior project agent configuration. |
| `pdfinfo.exe 'Project summary.pdf'` | 23 pages, A4, unencrypted PDF. |
| `pypdf.PdfReader('Project summary.pdf')` text extraction | Page 1 identifies Master Project Blueprint 2.1 as the planning baseline; page 23 states no code, cloud provisioning, API quota checks, training benchmarks, or conversion tests were performed for the document. |
| `codex --help` and `codex agents --help` | Installed CLI exposes `agents`, `--strict-config`, and project directory selection. Agent command center is for browsing sessions, not a second main agent. |
| Read `C:\Users\dwive\.codex\config.toml` | Existing user configuration has a trusted entry for this workspace and no `[agents]` roles. No user-level agent directory was found. It was not changed. |

## Configuration verification

| Check/command | Observed result |
| --- | --- |
| Bundled Python `tomllib` parse of `.codex/agents/*.toml` | Eight files, eight unique names, names match filenames, and each has nonempty `name`, `description`, and `developer_instructions`. |
| Bundled Python `tomllib` parse of `.codex/config.toml` | Parsed the final project configuration: `enabled = true` and `max_concurrent_threads_per_session = 3`. |
| `codex --strict-config -C <workspace> features list` | Exit 1: `--strict-config` is not supported for `codex features`. |
| `codex --strict-config -C <workspace> mcp list` | Exit 1: `--strict-config` is not supported for `codex mcp`. |
| `codex --strict-config -C <workspace> exec --help` | Exit 0 and help documents `--strict-config` for `exec`, but help does not prove loading of project roles. No new main agent was started. |
| `codex doctor --summary --no-color` with `CODEX_HOME` set | Configuration loaded; 19 ok, 1 idle, 6 notes, 4 warnings, 1 failure. The failure is elevated Windows sandbox provisioning. Optional MCP environment and local thread state warnings were also reported. This command checked provider connectivity; no application service was launched. |
| Independent delegated `security_qa` review | Reviewed files and blueprint read-only. Found no material scope conflict; parsed eight role files with required fields. The delegated thread received `AGENTS.md`, but did not expose proof that the custom `security_qa.toml` role was applied. It made no edits. |
| Final bundled Python assertion over `.codex/config.toml` and `.codex/agents/*.toml` | Exit 0: `PASS: eight unique valid agent files; project config: {'agents': {'enabled': True, 'max_concurrent_threads_per_session': 3}}`. |

The final assertion command was:

```powershell
& 'C:\Users\dwive\.cache\codex-runtimes\codex-primary-runtime\dependencies\python\python.exe' -c "import pathlib,tomllib; root=pathlib.Path('.codex'); files=sorted((root/'agents').glob('*.toml')); roles=[tomllib.loads(p.read_text(encoding='utf-8')) for p in files]; config=tomllib.loads((root/'config.toml').read_text(encoding='utf-8')); assert len(files)==len(set(r['name'] for r in roles))==8; assert all(p.stem==r['name'] and all(r.get(k) for k in ('name','description','developer_instructions')) for p,r in zip(files,roles)); assert config=={'agents':{'enabled':True,'max_concurrent_threads_per_session':3}}; print('PASS: eight unique valid agent files; project config:',config)"
```

Codex's [Subagents documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents) specifies standalone project agent files and says custom agent instructions cannot enforce a read-only sandbox. Actual custom-role discovery and hard read-only enforcement require a new parent session with appropriate sandbox settings; neither was demonstrated in this live session. Strict configuration parsing beyond TOML and `codex doctor` remains unverified because the read-only CLI subcommands rejected `--strict-config`, and starting another main agent is outside this prompt.

## Blockers and prerequisites

- The Windows sandbox helper failed with `helper_unknown_error: setup refresh had errors`; read-only escalated commands succeeded. `codex doctor` independently reported a sandbox provisioning failure. Diagnose before relying on local sandbox isolation.
- The blueprint's Module 0 information is still incomplete: CPU/RAM/GPU, full installed build toolchain, GitHub/Supabase/Gemini/Oracle accounts and entitlements, and daily availability. Windows, Codex CLI, bundled Python, Node.js, and Git executable were observed, but their application compatibility is untested.
- No application tests or integration tests can run until application code exists.

## Changed files

- `AGENTS.md`
- `.codex/config.toml`
- `.codex/agents/frontend_uiux.toml`
- `.codex/agents/backend.toml`
- `.codex/agents/database_auth.toml`
- `.codex/agents/ai_integration.toml`
- `.codex/agents/data_engineering.toml`
- `.codex/agents/machine_learning.toml`
- `.codex/agents/security_qa.toml`
- `.codex/agents/devops_performance.toml`
- `README.md`
- `project_initial_testing.md`

## 13 December 2026: working-tree recovery and independent review

This pass was limited to the requested agent setup. The worktree arrived with an interactive rebase in progress, `README.md` unmerged in the Git index, and the other tracked setup files deleted from the working tree. `git show HEAD:<path>` retained the eight role definitions, project config, instructions, testing record, and frozen PDF. Those twelve files were copied back into the working tree from `HEAD` without changing the Git index. The README working-tree text was resolved by combining its project description and setup instructions. The rebase was not continued, skipped, or aborted; no commit was made.

| Actual command or check | Observed result |
| --- | --- |
| `git status --porcelain=v2`, `git status`, `git ls-files -s`, `git ls-tree -r --name-only HEAD` | Interactive rebase was already in progress; `README.md` had two unmerged index stages. The tracked role files, config, AGENTS.md, PDF and testing record were missing from the worktree. No application source files were present. |
| Bundled Python `subprocess.run(["git", "cat-file", "blob", "HEAD:Project summary.pdf"])` and `pypdf.PdfReader` | Read all 23 pages from the frozen PDF in Git. It identifies Master Project Blueprint 2.1, dated 13 December 2026, and states it is a planning baseline without implementation or benchmark evidence. |
| `git show HEAD:.codex/agents/<role>.toml` for all eight existing roles; `git show HEAD:AGENTS.md`; `git show HEAD:.codex/config.toml` | Existing project configuration already defined exactly the requested eight scopes. We consolidated by restoring those files, rather than adding duplicate roles or removing older configuration. |
| Bundled Python `Path.write_bytes(subprocess.run(["git", "show", "HEAD:" + path], ...).stdout)` for the twelve missing tracked files | Restored twelve files in the working tree, including the PDF; Git index unchanged. |
| Bundled Python `tomllib` assertion over `.codex/config.toml` and `.codex/agents/*.toml` | Exit 0: `PASS: eight unique role files, required fields, project config TOML`. Names match filenames; config is `enabled=true` with a three-subagent concurrency cap. |
| Local `codex --help`, `codex agents --help`, `codex --strict-config -C <workspace> exec --help`, `codex debug --help` | CLI exposes project selection, subagent command center, and strict-config support for `exec`. The help checks exited successfully but do not prove actual custom-role discovery or loading. |
| [Codex Subagents documentation](https://learn.chatgpt.com/docs/agent-configuration/subagents) | Documents project-scoped `.codex/agents/*.toml`, the three required role fields, and `[agents]` configuration keys. It states subagents inherit the parent sandbox and custom instructions cannot create a separate read-only sandbox. |
| Independent `security_qa` delegated read-only review | Reviewer reported eight valid distinct role files, requested scope and approval rules, and no material configuration issue. It made no edits. The delegated thread did not demonstrate that Codex applied the custom role file or enforce a separate read-only sandbox. |
| `git diff --check`, `git status --short`, `git ls-files -u README.md` | No whitespace error reported; Git emitted LF/CRLF warnings. The README index conflict remains (`AA README.md`), and restored text files appear modified in this in-progress rebase. |
| Three initial sandboxed `exec_command` checks | All failed before command execution with `helper_unknown_error: setup refresh had errors`. The subsequent read-only verification commands succeeded through auto-reviewed escalation. |
| Final bundled Python assertion, `git diff --check`, `git diff --numstat`, `git status --short`, `git ls-files -u README.md` | Exit 0 for the assertion: exactly eight roles, expected config, no README conflict markers in the working-tree file, and PDF bytes match `HEAD`. `git diff --check` reported no whitespace errors but did emit LF/CRLF warnings. `git diff --numstat` showed no textual changes to restored agent/config/instruction files; README and this record have textual edits. The README index still has stages 2 and 3. |

The current worktree has the requested configuration and documentation, but the pre-existing rebase still needs its README index conflict resolved and an authorized `git rebase --continue`. That action may create a commit and was not performed under the owner's approval rule. Actual custom-role selection in a fresh parent session and hard read-only delegation remain unverified. No application components, contracts, integrations, deployments, or related tests were run.

### Files changed in this pass

- Restored in the working tree from `HEAD`: `AGENTS.md`, `Project summary.pdf`, `.codex/config.toml`, all eight `.codex/agents/*.toml`, and `project_initial_testing.md`.
- Resolved working-tree content: `README.md`.
- Extended this record: `project_initial_testing.md`.

## 13 December 2026: skill audit and project skills

Scope: skill review and authoring only. The blueprint was rechecked as a 23-page planning baseline, including its stack and ML pipeline sections. `rg --files` showed no application source; no application contract, component, integration, or deployment test was possible or claimed. Current `git status` is on `main`, up to date with `origin/main`; the earlier rebase and README index conflict were resolved outside this pass. This pass did not modify the Git index.

| Actual command or check | Observed result |
| --- | --- |
| `Get-Content AGENTS.md`, `Get-Content README.md`, `Get-Content project_initial_testing.md`, `rg --files`, `git status --short` | Project rules and historical record read. Workspace has planning/configuration files and no application source. Initial sandboxed `exec_command` calls failed before execution with `helper_unknown_error: setup refresh had errors`; subsequent read-only checks used auto-reviewed escalation. |
| Bundled Python `pypdf.PdfReader('Project summary.pdf')` | 23 pages; page 1 identifies Master Project Blueprint 2.1. Relevant stack, pipeline, security and testing sections were consulted. |
| `Get-Content 'C:\Users\dwive\.codex\skills\.system\skill-creator\SKILL.md'` | Read skill structure, frontmatter, naming, and validation guidance. |
| `Get-ChildItem 'C:\Users\dwive\.codex\skills'`, recursive file listings and `Get-Content` on each candidate `SKILL.md`, `LICENSE.txt`, metadata and executable script | Six relevant installed user-level skills identified; only Playwright has a runtime script. The general Supabase skill is absent. Full source/version/license/script/dependency/permission findings are in `docs/skill_registry.md`. |
| `Get-FileHash <installed-skill>/SKILL.md -Algorithm SHA256` for each of six installed candidates | SHA-256 values recorded in `docs/skill_registry.md`; independent reviewer recomputed and matched all six, along with file counts. |
| `Get-FileHash 'C:\Users\dwive\.codex\skills\web-design-guidelines\references\command.md' -Algorithm SHA256` | `D246B026F4F29B5823A9CC857F9EDF3D2507002E055E32040CADEAF3B38E0234`, matching that skill's declared pinned guideline snapshot. |
| `codex debug prompt-input --help`, `codex --version` | CLI version `0.177.3`; debug help was inspected without starting another main session. [Codex Build Skills](https://learn.chatgpt.com/docs/build-skills) documents `.agents/skills` project discovery. The independent reviewer reported both new skill names in its available-skill context; the current parent session did not restart. |
| Official publisher pages and docs listed in `docs/skill_registry.md`; [FastAPI](https://fastapi.tiangolo.com/reference/dependencies/), [Gemini](https://aistudio.google.com/docs/structured-output), [PyTorch](https://docs.pytorch.org/tutorials/beginner/transfer_learning_tutorial.html), and [Docker](https://docs.docker.com/compose/how-tos/use-secrets/) documentation | Publisher paths and current reference URLs inspected. No provider account, API, package manager, model, container, or cloud resource was used. No external skill was installed or copied. |
| Bundled Python `quick_validate.py .agents\skills\automated-ml-pipeline` and `quick_validate.py .agents\skills\feature-completion-check` | Both exited 1 before validating: `ModuleNotFoundError: No module named 'yaml'`. No package was installed. |
| Bundled Python read-only assertions over `.agents/skills/*/SKILL.md`, followed by `git diff --check`, `git status --short`, `Test-Path '.git\rebase-merge'` | Exit 0: `PASS: project skills, frontmatter, no scripts, provenance, README scope`. Two expected names, required frontmatter fields, version `1.0.0`, no scripts, license identifier/hash provenance, and updated README scope were checked. `git diff --check` reported no whitespace error, only an LF/CRLF warning. Rebase path was absent (`False`). |
| Independent `security_qa` read-only review | Reviewer found three documentation gaps: README scope, missing skill-pass testing record, and missing license identifier/image hash in pipeline provenance. The README and skill were corrected, then the assertions above passed. Reviewer also confirmed local skill fingerprints, file counts, blueprint alignment, and no unsafe execution instruction; it made no edits. |
| Independent `security_qa` read-only retest | The three findings were fixed. Reviewer identified one remaining README wording error about requiring a restart for discovery; it was corrected to restart Codex only if the new skills do not appear. No files were edited by the reviewer. |
| Final bundled Python manifest/documentation assertion, `git diff --check`, `git status --short`, `git ls-files -u` | Exit 0: `PASS: two valid project skill manifests, provenance, README, test record`. No whitespace error or unmerged paths; Git emitted LF/CRLF warnings. Modified README and this record; untracked `.agents/` and `docs/` contain the new skills and registry. |

The custom skills contain instructions only. The `playwright` wrapper uses unpinned `npx --yes --package @playwright/cli`, which could download software; it was not executed. The Vercel web-design skill's redistribution license was not verified, so it was not copied into this project. Upstream release commits for other installed snapshots remain unverified; the local hashes pin what was audited. The repository's own license has not yet been selected. Future implementation still needs the Module 0 prerequisite inventory and approval for any installation, spending, destructive action, commit, push, or deployment.

### Files changed in this pass

- `.agents/skills/automated-ml-pipeline/SKILL.md`
- `.agents/skills/feature-completion-check/SKILL.md`
- `docs/skill_registry.md`
- `README.md`
- `project_initial_testing.md`

## 13 December 2026: public Next.js website

Scope: the seven public routes and browser-only guest demo requested in the current prompt. The frozen 23-page Master Project Blueprint 2.1, `AGENTS.md`, existing role configuration, skill guidance, and repository baseline were read before implementation. No application code existed at the start of this pass. The public website needs no backend or database contract yet: demo input stays in browser state, the contact form explicitly does not deliver, and login/training are marked unavailable. No service, dataset, model, account, or deployment was created.

### Prerequisites and dependencies

| Actual command or check | Observed result |
| --- | --- |
| `node --version`; `npm --version`; Chrome executable check | Node `v22.17.1`, npm `10.9.2`, and local Chrome at `C:\Program Files\Google\Chrome\Application\chrome.exe` were available. |
| `npm view` for the approved Next.js, React, Tailwind, Motion, Lucide, TypeScript, ESLint, and Radix packages and peer requirements | Current package versions and peer requirements were checked before pinning. TypeScript was pinned to `5.9.3` because the checked Next ESLint config peer range excludes TypeScript 7. The exact installed direct versions are in `apps/web/package.json` and `package-lock.json`. |
| `npm install --ignore-scripts --no-audit --no-fund --cache .npm-cache` | Exit 0; added 410 packages. No lifecycle scripts ran. npm printed a deprecation warning for `eslint@9.39.5` during resolution. |
| `npm install --save-dev --save-exact @playwright/test@1.66.0 --workspace apps/web --ignore-scripts --no-audit --no-fund --cache .npm-cache` | Exit 0; added 3 packages. Existing Chrome was used for browser tests; no browser download was performed. |
| `npm ls --depth=0 --workspaces` | Exit 0. Pinned public-site dependencies resolved. npm also listed three extraneous local packages (`@emnapi/runtime`, `@img/sharp-wasm32`, `tslib`); they are not declared app dependencies and were not pruned in this pass. |

### Individual and connected verification

| Actual command or check | Observed result |
| --- | --- |
| `node --experimental-strip-types --test tests/validation.test.mjs` in `apps/web` | Exit 0; five validation tests passed for guest project/classes and contact fields. |
| `npm run test --script-shell=powershell` | Exit 0; same five tests passed from the workspace root after the review fixes. A first `npm run test` attempt with npm's default managed Windows `cmd` script shell failed before producing test output; the PowerShell script-shell option worked and is documented in README. |
| `npm run lint --script-shell=powershell` | Exit 0 after fixing a React effect state update, two unused imports, and an anonymous PostCSS export. |
| `npm run typecheck --script-shell=powershell` | Exit 0. |
| `npm run build --script-shell=powershell` | Exit 0; Next.js 16.5.1 compiled, checked TypeScript, and statically rendered `/`, `/about`, `/contact`, `/docs`, `/privacy`, `/terms`, and `/cookies` (plus the framework not-found route). |
| `npm run start --workspace apps/web --script-shell=powershell` in one terminal, then `npm run test:e2e --script-shell=powershell` in another | Production server started at `http://localhost:3000`; final browser run exited 0 with seven passing tests. They cover seven routes and headings, anchor navigation, theme persistence and visible keyboard focus, guest validation/preview/reset/register notice, video fallback, contact validation with no delivery claim, absence of data-bearing requests (including plus-encoded form values), blocked-read and write-only storage resilience, skip link, mobile menu, 390px/320px overflow, and reduced-motion behavior. |
| Playwright screenshots at desktop and mobile widths; visual inspection | Home layout, navigation, cards, text, and mobile wrapping were inspected. Screenshots are ignored under `apps/web/test-results/` and are not shipped as product assets. |
| `git diff --check`; `git status --short`; `rg --files apps/web` | No whitespace error; Git reported only an LF/CRLF warning for README. The working tree contains the root workspace files, web app, lockfile, and README edits; no commit or deployment was made. |

The first browser test iteration found mismatched test expectations for the Cookies heading, client-navigation timing, and Next's route announcer. Those test assertions were corrected. A later theme test initially raced hydration after reload; it now waits for the selected theme. After the independent review fixes, a six-test browser run passed. The expanded seven-test run then failed once because the mobile FAQ assertion read the URL before client navigation completed (six passed, one failed); the assertion now waits for the URL, and the final run passed seven of seven. The in-app browser could not initialize (`helper_unknown_error: setup refresh had errors`), so the same production build was checked with local Chrome through Playwright. Some sandboxed shell calls also failed before execution with the same helper error; auto-reviewed escalated commands completed the checks.

### Independent security and QA review

The existing `security_qa` specialist reviewed the implementation read-only. It found that the theme select's CSS suppressed visible focus and that unguarded `localStorage` could throw when storage is denied. It also requested broader network observation than a POST-only check. On read-only retest, the reviewer identified a readable stale theme value after write-only storage failure and a request assertion that missed `+`-encoded spaces; it also pointed out that the public-site testing record was still missing. The focus style, guarded storage fallback, URLSearchParams request check, write-only storage browser case, and this record were changed. The individual test, lint, typecheck, build, and seven connected browser tests above were rerun successfully after the source fixes. The reviewer made no edits. No authentication, ownership, or RLS check applies to the current local-only public pages; those controls remain required when a connected feature is built.

### Files changed in this pass

- Root: `.gitignore`, `package.json`, `package-lock.json`, `README.md`, `project_initial_testing.md`.
- Web configuration: `apps/web/package.json`, `components.json`, `eslint.config.mjs`, `next-env.d.ts`, `next.config.ts`, `postcss.config.mjs`, `tsconfig.json`.
- Web app: `apps/web/src/app/**` (seven public routes, layout, styles, loading/error/not-found), `apps/web/src/components/**` (navigation, theme, homepage, guest demo, contact form, and reusable UI), `apps/web/src/lib/**` (content data, utilities, validation).
- Tests: `apps/web/tests/validation.test.mjs`, `apps/web/tests/browser.test.mjs`.

### Remaining work and owner inputs

This pass does not implement authentication, real project creation, contact delivery, video playback, robot/chatbot, PWA, training, backend, or database. The site labels those items planned or unavailable. The owner needs to confirm branding, contact details and delivery method, legal draft text, and the later demo video before launch. Approval is required before the next prompt's work, any further installation, commit, push, spending, or deployment. Final, pre-deployment, and post-deployment test records remain separate future stages.

## 14 December 2026: authentication foundation and local verification

Scope: Supabase Auth SSR routes and forms, a strictly verified FastAPI own-profile endpoint, PostgreSQL profile/role migration and RLS, and a minimal dashboard. The main thread reread `AGENTS.md` and the 23-page frozen Blueprint 2.1 (auth journey, stack, schema, security, and acceptance pages) and inspected the public-site code before changing behavior. The relevant existing frontend, backend, and database specialists were assigned distinct write paths, but their new turns remained `pending_init` without edits; the main thread interrupted them and took file ownership. The existing Security and QA specialist performed an independent read-only review. No new main agent, service account, hosted database, dataset, commit, push, or deployment was created.

### Prerequisites, installation, and contract

| Actual command or check | Observed result |
| --- | --- |
| `rg --files`, `git status --short`, and reads of `AGENTS.md`, `README.md`, and relevant Next.js components | Public-site code existed; no backend, auth routes, or database migration existed at the start of this pass. The preexisting public-site work was preserved. |
| Bundled Python `pypdf.PdfReader('Project summary.pdf')` on relevant pages | Read all 23-page planning baseline and authentication, stack, database, security, and testing passages. The blueprint itself provides no implemented service or benchmark evidence. |
| `node --version`, `npm --version`, `python --version`, `py -3.11 --version`, `docker --version`, `docker info`, `docker image ls`, `psql --version`, `supabase --version` | Node `v22.17.1`, npm `10.9.2`, Python `3.12.10`, Docker `29.10.1` with a working daemon and an existing `postgres:17` image. Python 3.11, host `psql`, and Supabase CLI were absent. The bundled PDF Python was 3.12.14. |
| Environment variable name inventory for Supabase/database/SMTP/Google | No such configured variable names were found; secret values were not read or printed. There was no configured Supabase, email, or Google test service. |
| `npm view` checks for Supabase SSR/JS, React Hook Form, resolver and Zod versions/peers | Selected exact versions `@supabase/ssr@0.12.7`, `@supabase/supabase-js@2.120.0`, `react-hook-form@7.93.0`, `@hookform/resolvers@7.0.16`, and `zod@4.6.7`. Supabase SSR required supabase-js `^2.114.0`; the chosen version satisfies it. |
| `npm install --save-exact --workspace apps/web @supabase/ssr@0.12.7 @supabase/supabase-js@2.120.0 react-hook-form@7.93.0 @hookform/resolvers@7.0.16 zod@4.6.7 --ignore-scripts --no-audit --no-fund --cache .npm-cache` | Exit 0, added 24 packages. No lifecycle scripts ran. These packages implement the named auth/frontend stack. |
| `python -m pip index versions` for FastAPI, SQLAlchemy, Alembic, PyJWT, psycopg, Pydantic, HTTPX, Uvicorn, pytest and cryptography | Available versions inspected before pinning API direct dependencies in `apps/api/pyproject.toml`. No global Python packages were installed. |
| `python -m venv apps/api/.venv`; `& 'apps/api/.venv/Scripts/python.exe' -m pip install -e 'apps/api[test]'` | Both exited 0; pinned API/test packages installed only in the ignored local virtual environment. Python 3.12 was used for tests because the blueprint's 3.11 baseline was absent locally. |
| Read installed feature-completion, Supabase Postgres and Python/Next security guidance; consulted current official Supabase/Next.js docs | Auth and RLS contracts were bounded in `docs/auth_contract.md`. The docs confirmed SSR cookie refresh, `getClaims`/`getUser` roles, asymmetric JWKS, token-hash email templates, Google PKCE callback, local/global sign-out limits, and rate limiting. |

The migration authority is `apps/api/alembic/versions/20261214_0001_identity.py`; it creates `profiles`, `user_roles`, a guarded idempotent signup trigger, grants, and RLS. The runtime database login must assume the no-login `image_automl_api` SELECT-only role. FastAPI sets a transaction-local verified user ID and queries only that profile. This design was tested locally; no migration was applied to a hosted Supabase database.

### Isolated checks before connected tests

| Actual command | Observed result |
| --- | --- |
| `npm run test --script-shell=powershell` | Final exit 0: 11 of 11 guest/auth schema, redirect, recovery-kind, and signed-cookie tests passed. Node printed its experimental type-stripping warning. Earlier auth test runs passed 9/9 and 10/10 before the additional checks were added. |
| `npm run lint --script-shell=powershell` | Final exit 0; no ESLint findings. An early lint run failed on React ref/purity warnings and was fixed with form state and `useWatch`. |
| `npm run typecheck --script-shell=powershell` | Final exit 0. An early typecheck found an incorrect `headers.get` call in Supabase SSR proxy cookie handling; it was corrected to the typed header map. |
| `& 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_auth.py apps/api/tests/test_profile.py -q` | Final exit 0: 7 of 7 isolated JWT/current-user/host-validation and profile-route tests passed. One Starlette `httpx` TestClient deprecation warning; no `httpx2` dependency was added. The earlier run was 6/6 before the host test was added. |
| `npm run build --script-shell=powershell` | Final exit 0: Next.js 16.5.1 compiled and typechecked. Seven public routes and `/register`, `/forgot-password` were static; `/login`, `/verify-email`, `/reset-password`, `/auth/callback`, and `/dashboard` were dynamic. No auth service was configured during build. |

### Connected local checks

| Actual command or check | Observed result |
| --- | --- |
| `docker run --rm --name image-automl-auth-final -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1::5432 -d postgres:17`; `docker port ...`; `docker exec ... pg_isready -U postgres` | Started an isolated disposable Postgres 17 container on loopback port 51758 with no image download. Readiness passed. It had no external/public port. The earlier disposable migration check also ran successfully and was stopped. |
| `Get-Content apps/api/tests/postgres_bootstrap.sql -Raw \| docker exec -i image-automl-auth-final psql -U postgres -v ON_ERROR_STOP=1` | Exit 0: created only the test `auth.users`, `auth.uid()`, and anon/authenticated roles; inserted two test identities. This was not a Supabase service. |
| `$env:DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:51758/postgres'; & 'apps/api/.venv/Scripts/alembic.exe' -c apps/api/alembic.ini upgrade head` | Exit 0: the real Alembic migration applied to the disposable database. A prior offline `upgrade head --sql` also compiled and applied to a separate disposable Postgres instance; its temporary SQL file was removed after testing. |
| `Get-Content apps/api/tests/postgres_rls.sql -Raw \| docker exec -i image-automl-auth-final psql -U postgres -v ON_ERROR_STOP=1` | Exit 0: backfill and signup trigger passed; two authenticated users saw only their own profile/role; authenticated role update and API role profile update were denied; anon read was denied. Output ended `RLS PASS: backfill, trigger, two users, role denial, API scope, anon denial`. |
| `docker exec image-automl-auth-final psql -U postgres -v ON_ERROR_STOP=1 -c 'CREATE ROLE api_login LOGIN'`; same command with `GRANT image_automl_api TO api_login` | Both exited 0 in the disposable database. The test login could assume only the migration's read role; no real credential was created. |
| `$env:TEST_DATABASE_URL='postgresql+psycopg://api_login@127.0.0.1:51758/postgres'; & 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_profile_postgres.py -q` | Exit 0: 2 of 2 API-to-Postgres tests returned the verified test identity's own row despite an unrelated user ID in the query string. The bearer identity was mocked; the database query and RLS were real local Postgres. One Starlette TestClient deprecation warning. |
| `docker stop image-automl-auth-final` | Exit 0: the disposable database was stopped and auto-removed. The stale disposable container from the interrupted turn was also stopped and auto-removed before this test. |
| `npm run start --workspace apps/web --script-shell=powershell` in one terminal, then `npm run test:e2e --script-shell=powershell` in another | Final exit 0: 10 of 10 Chrome production-browser tests passed. They cover the seven public routes, five visible auth pages, honest unconfigured/invalid-link states, blocked dashboard, safe callback redirect, independent password eyes, strength text, 320px layout, theme, guest demo, contact, and mobile navigation. Earlier browser iterations failed on test selectors/timing and a CSS capitalization mismatch; those were corrected, and the final 10/10 run passed. The tests did not perform real Supabase signup/email/OAuth. |

### Independent Security and QA review

The existing `security_qa` specialist reviewed code and tests read-only. Its first pass identified a hardcoded API host allowlist and an untrusted `type=recovery` flag that could label an ordinary successful code exchange as recovery. It also requested updated setup/testing records. The API now validates configured exact `API_ALLOWED_HOSTS`; recovery requires successful `verifyOtp` of a recovery token hash, while OAuth and confirmation codes cannot create the recovery marker. Confirmation returns to login without applying a new browser session, reducing forwarded-link login confusion. The proxy now sets `private, no-store` whenever auth cookies refresh. The reviewer corrected its earlier cache concern after checking pinned Supabase SSR behavior; unconditional no-store remains a defense-in-depth choice. Independent read-only retest found those source fixes and no remaining concrete defect in the changed paths. The reviewer did not edit files. This testing section was appended after the reviewer's last read, then checked by the main thread.

The automatic approval reviewer briefly returned a usage-limit rejection for a documentation patch and the independent reviewer's later reads; that action did not execute at the time. Review access returned on the next turn. The documentation patch was then applied normally, and review was completed. A default sandbox shell still failed with `helper_unknown_error: setup refresh had errors`; auto-reviewed escalated commands completed the checks.

### Limits and owner actions

No Supabase project, SMTP, Google OAuth, real credentials, or two hosted test users were available. Real email delivery, confirmation and resend links, Google consent/cancellation, recovery token reuse, session refresh/global revocation timing, hosted RLS, and full browser-to-Supabase-to-API-to-database flow remain unverified. The local two-user test uses a Supabase Auth schema stub and mocked bearer identity. The owner must configure Supabase email confirmation, asymmetric JWT keys, exact Site URL/redirects and token-hash templates, SMTP capacity if required, Google provider, a least-privilege API database login, server-only recovery secret, and two test accounts. Run hosted migration and live-flow tests only with owner approval. Python 3.11 compatibility, final legal text, and public HTTPS are also unverified. No production data or paid service was used; no commit, push, or deployment was made. Final/pre/post-deployment test records remain separate future stages.

### Files changed in this auth pass

- Workspace/docs: `.gitignore`, `package-lock.json`, `README.md`, `docs/auth_contract.md`, `project_initial_testing.md`.
- Web configuration/existing site: `apps/web/package.json`, `apps/web/proxy.ts`, `apps/web/next-env.d.ts` (Next-generated update), `apps/web/AGENTS.md` (Next dev-generated guidance), `apps/web/.env.example`, `apps/web/src/app/globals.css`, `apps/web/src/components/site-header.tsx`, `apps/web/src/components/guest-demo.tsx`, `apps/web/src/app/docs/page.tsx`, `apps/web/src/app/privacy/page.tsx`, `apps/web/src/app/terms/page.tsx`, `apps/web/src/app/cookies/page.tsx`, `apps/web/tests/browser.test.mjs`.
- Auth UI/routes: `apps/web/src/app/auth/callback/route.ts`, `apps/web/src/app/login/page.tsx`, `apps/web/src/app/register/page.tsx`, `apps/web/src/app/forgot-password/page.tsx`, `apps/web/src/app/reset-password/page.tsx`, `apps/web/src/app/verify-email/page.tsx`, `apps/web/src/app/dashboard/page.tsx`, `apps/web/src/app/dashboard/loading.tsx`.
- Auth components: `apps/web/src/components/auth/auth-shell.tsx`, `forgot-form.tsx`, `google-button.tsx`, `login-form.tsx`, `logout-button.tsx`, `password-input.tsx`, `register-form.tsx`, `reset-form.tsx`, `verify-panel.tsx`.
- Auth libraries/tests: `apps/web/src/lib/auth/browser.ts`, `callback-kind.ts`, `config.ts`, `recovery-cookie.ts`, `redirect.ts`, `server.ts`, `validation.ts`; `apps/web/tests/auth.browser.test.mjs`, `auth.validation.test.mjs`, `recovery-cookie.test.mjs`.
- API/config/migration: `apps/api/.env.example`, `apps/api/pyproject.toml`, `apps/api/alembic.ini`, `apps/api/alembic/env.py`, `apps/api/alembic/versions/20261214_0001_identity.py`, `apps/api/app/main.py`, `apps/api/app/api/__init__.py`, `apps/api/app/api/v1/__init__.py`, `apps/api/app/api/v1/profile.py`, `apps/api/app/core/__init__.py`, `apps/api/app/core/auth.py`, `apps/api/app/core/config.py`, `apps/api/app/core/database.py`, `apps/api/app/models/__init__.py`, `apps/api/app/models/identity.py`, `apps/api/app/schemas/__init__.py`, `apps/api/app/schemas/profile.py`, `apps/api/app/__init__.py`.
- API tests: `apps/api/tests/postgres_bootstrap.sql`, `postgres_rls.sql`, `test_auth.py`, `test_profile.py`, `test_profile_postgres.py`.
## 14 December 2026: dashboard, projects and preferences in progress

The main thread reread `AGENTS.md` and the frozen 23-page Blueprint 2.1 (pages 4–6, 16–17, 18, 20 and 22), inspected the auth/Next/FastAPI/Alembic baseline, and selected the existing frontend, backend, database and Security/QA specialists. The first three specialists failed before edits because the agent service returned a usage-limit error. The main thread took their paths; no concurrent writes occurred. Security/QA was asked for an independent read-only review after implementation. A default read-only shell call failed with `helper_unknown_error: setup refresh had errors`; auto-reviewed escalated reads and workspace patches worked.

### Actual commands and results

| Command or check | Observed result |
| --- | --- |
| Bundled `pypdf.PdfReader('Project summary.pdf')` extraction | Confirmed 23 pages and read the dashboard, navigation, stack, schema, status, security and release-gate passages. System Python lacked `pypdf`; the existing Codex primary runtime supplied it. |
| `npm view @tanstack/react-query version peerDependencies --json` | Returned version `5.108.7`, React 18/19 peers. The blueprint and current prompt approve TanStack Query. |
| `npm install --save-exact --workspace apps/web @tanstack/react-query@5.108.7 --ignore-scripts --no-audit --no-fund --cache .npm-cache --script-shell=powershell` | **Not executed.** Automatic approval review rejected it because the session hit a usage limit. No alternative install path was used. This blocks frontend typecheck/build and connected browser verification of the new dashboard. |
| `& 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_auth.py apps/api/tests/test_profile.py apps/api/tests/test_dashboard_contract.py -q` | Final exit 0: 10 isolated API/validation tests passed. One Starlette TestClient/httpx deprecation warning. The first new preferences test failed 422 because its test override used a Pydantic class as a dependency; a lambda override fixed the harness, and retest passed. |
| `npm run typecheck --script-shell=powershell` | Exit 1: `@tanstack/react-query` is absent because its install was rejected; TypeScript also reported resulting contextual-type errors. No passing frontend typecheck is claimed. |
| `npm run lint --script-shell=powershell` | Final exit 0 after independent review fixes. First run found a profile state update inside a React effect; the component now derives initial input values and rerun passed. |
| `npm run test --script-shell=powershell` | Final exit 0: 13 of 13 public/auth/dashboard proxy unit tests passed. First dashboard test run failed because Node 22 type stripping does not support a TypeScript parameter property; the utility now uses a normal class field and retest passed. |
| `docker run --rm --name image-automl-dashboard-final -e POSTGRES_HOST_AUTH_METHOD=trust -p 127.0.0.1::5432 -d postgres:17`; `docker port`; `pg_isready` | Disposable existing Postgres 17 image started on loopback port 54774 and reported ready. No cloud database or public port was used. |
| `Get-Content apps/api/tests/postgres_bootstrap.sql -Raw \| docker exec -i image-automl-dashboard-final psql -U postgres -v ON_ERROR_STOP=1` | Exit 0: loaded local Auth schema stub and two identities. |
| `$env:DATABASE_URL='postgresql+psycopg://postgres@127.0.0.1:54774/postgres'; & 'apps/api/.venv/Scripts/alembic.exe' -c apps/api/alembic.ini upgrade head` | Exit 0: identity and new project/preferences migrations applied to disposable Postgres. |
| `Get-Content apps/api/tests/postgres_rls.sql -Raw \| docker exec -i image-automl-dashboard-final psql -U postgres -v ON_ERROR_STOP=1` | Exit 0: original profile/role two-user RLS checks passed after both migrations. An earlier rerun on a reused database failed its expected original name because the new test had updated that name; clean-run order passed. |
| `Get-Content apps/api/tests/postgres_projects_rls.sql -Raw \| docker exec -i image-automl-dashboard-final psql -U postgres -v ON_ERROR_STOP=1` | Exit 0: two owners, class isolation, read-only API role, bounded profile/preferences write role, and denied project writes passed. The SQL test seeded three projects across two owners. |
| `$env:TEST_DATABASE_URL='postgresql+psycopg://dashboard_api_login@127.0.0.1:54774/postgres'; & 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_profile_postgres.py -q` | Exit 0: original two-user profile API checks passed before the new SQL test changed a seeded name. |
| `$env:TEST_DATABASE_URL='postgresql+psycopg://dashboard_api_login@127.0.0.1:54774/postgres'; & 'apps/api/.venv/Scripts/python.exe' -m pytest apps/api/tests/test_dashboard_postgres.py -q` | Final exit 0: 3 connected API/Postgres tests passed for two users, summary, search, filter, pagination, detail, profile and preference writes. Bearer identities were mocked; database/RLS were real local Postgres. Initial run found optional-filter SQL type inference failure and a test-order preference assumption; both were corrected and retested. |
| `docker stop image-automl-dashboard-final` | Exit 0: disposable database stopped and auto-removed. An earlier disposable iteration was also stopped and auto-removed. |
| Clean disposable `image-automl-dashboard-patch-check` on loopback port 54453: bootstrap, `alembic upgrade head`, `postgres_projects_rls.sql`, least-privilege login, `test_dashboard_postgres.py -q`, then `docker stop` | All commands exited 0; RLS output was `PROJECT RLS PASS` and 3 of 3 connected API/Postgres tests passed after adding field-specific PATCH. The container stopped and auto-removed. |
| `git diff --check` | Exit 0; Git printed LF/CRLF conversion warnings but no whitespace error. |

### Current limits and changed files

The new Next dashboard UI and same-origin server proxy are coded, but TanStack Query is not installed. The current running production site is the previous successful build, not proof that the new dashboard renders. No frontend typecheck/build, new browser test, real hosted Supabase session, email/password change, or mobile dashboard check has passed in this pass. Model count, architectures and progress remain `null`/unavailable because no authoritative job/model tables exist. Project creation, assistant, notification delivery, deletion and admin tools are explicitly pending. The local two-user test uses an Auth schema stub, not two hosted Supabase accounts. No hosted migration, spending, commit, push or deployment occurred.

The existing Security/QA specialist independently reviewed source read-only. It found old-account identity UI after a session switch, an ignored global sign-out error after password change, missing mobile drawer focus/Escape/inert handling, silent preference save failures, and a full-object preference write race. The main thread fixed these with immediate old-UI hiding and full reload, checked sign-out result, focus transfer/trap/return and inert background, visible alerts, pending controls, and field-specific validated PATCH with narrow SQL updates. The reviewer performed a read-only source retest and found no remaining concrete defect in the revised paths. It made no edits and ran no tests; the main thread reran lint, 13 frontend unit tests, 10 isolated API tests and 3 connected local API/Postgres tests after affected fixes. Browser and hosted-service review limits remain above.

### Processing pipeline contract pass (2026-12-18)

| Command or check | Observed result |
| --- | --- |
| `py_compile` for processing API, schemas, worker boundary, and migration | Exit 0. |
| Disposable Postgres 17 bootstrap plus `alembic upgrade head` | Exit 0; migration head is `20261218_0004`, and both `processing_jobs` and `processing_events` exist. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\tsc.cmd --noEmit --pretty false` | Exit 0 after narrowing the same-origin proxy allowlist for processing routes. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\eslint.cmd .` | Exit 0. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\next.cmd build` | Exit 0; project detail/status routes compiled. |
| API regression suite: `pytest -q apps/api/tests/test_wizard_schemas.py apps/api/tests/test_ai_analysis.py apps/api/tests/test_auth.py apps/api/tests/test_profile.py apps/api/tests/test_dashboard_contract.py` | Exit 0: 24 passed, 1 existing Starlette/httpx deprecation warning. |
| Attempted `pip install celery==5.6.0 redis==7.1.0` | Blocked by automatic approval review because this is a new environment installation. No installation occurred. |
| `pytest -q apps/api/tests/test_data_security.py apps/api/tests/test_wizard_schemas.py apps/api/tests/test_ai_analysis.py` | Exit 0: 18 pure validation/AI contract tests passed, including conservative license decisions, private URL rejection, image signature/size checks, deterministic group-aware split coverage, and mocked Gemini parsing. |
| `pytest -q apps/api/tests/test_ml_registry.py` | Exit 0: 3 ML registry/training-contract tests passed. The five architecture specifications, head replacement contract, CPU bounds, deterministic seed/config, and safe checkpoint metadata were checked. Real model construction/training was not claimed because PyTorch and Torchvision are absent. |
| `pytest -q apps/api/tests/test_evaluation.py` | Exit 0: 3 evaluation tests passed for metrics, confusion data, deterministic ranking, tie handling, and missing benchmark behavior. |
| Disposable Postgres `alembic upgrade head` after evaluation migration | Exit 0: head `20261218_0005`; `evaluation_runs` and `evaluation_benchmarks` tables exist with owner-scoped read policies. |
| `pytest -q apps/api/tests/test_evaluation.py apps/api/tests/test_ml_registry.py apps/api/tests/test_data_security.py apps/api/tests/test_wizard_schemas.py apps/api/tests/test_ai_analysis.py apps/api/tests/test_auth.py apps/api/tests/test_profile.py apps/api/tests/test_dashboard_contract.py` | Exit 0: 34 tests passed, 1 existing Starlette/httpx deprecation warning. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\next.cmd build` after comparison integration | Exit 0: dashboard project detail and comparison code compiled and production routes generated. |
| Owner-approved `npm install --save-exact --workspace apps/web recharts@2.15.4 --ignore-scripts --no-audit --no-fund --cache .npm-cache --script-shell=powershell` | Exit 0: 34 packages added. npm reported that the selected 2.x line is deprecated; no newer chart upgrade was made without a separate version approval. |
| `pytest -q apps/api/tests/test_model_dashboard.py apps/api/tests/test_evaluation.py` | Exit 0: 5 tests passed for typed model detail contracts, missing-data behavior, metric orientation, and ranking. |
| Disposable Postgres `alembic upgrade head` after model-dashboard migration | Exit 0: head `20261218_0006`; model detail metadata columns are present. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\tsc.cmd --noEmit --pretty false` and ESLint | Typecheck exit 0; ESLint exit 0 with one existing comparison-panel hook warning and no errors. |
| Owner-approved `apps/api/.venv/Scripts/python.exe -m pip install torch==2.9.1 torchvision==0.24.1` | Exit 0: CPU wheels installed into the API virtual environment. `torch 2.9.1+cpu`, `torchvision 0.24.1+cpu`, CUDA unavailable. |
| CPU forward check with MobileNetV3-Large and ResNet50, `pretrained=False`, input `(1,3,224,224)` | Exit 0: both returned `(1, 2)` logits. No pretrained weights were downloaded. |
| Initial ML registry test after dependency install | First run failed because the old test called the default pretrained path and downloaded the ResNet50 weight. The test was corrected to use `pretrained=False`; no training metric was claimed. Retest `pytest -q apps/api/tests/test_ml_registry.py apps/api/tests/test_model_dashboard.py apps/api/tests/test_evaluation.py` exited 0: 8 passed. |
| Owner-approved pretrained load check for MobileNetV3-Large and ResNet50 | Exit 0: `torch 2.9.1+cpu`, `torchvision 0.24.1+cpu`; both torchvision default weights loaded and classifier heads produced valid models. No training or evaluation metric was run. |
| Owner-approved `apps/api/.venv/Scripts/python.exe -m pip install celery==5.6.0 redis==7.1.0` | Exit 0. Import check returned Celery 5.6.0 and Redis 7.1.0; `celery_app is None` because `VALKEY_URL` is not configured. No worker or external queue was started. |
| Disposable `valkey/valkey:8-alpine` on loopback port 62962; `VALKEY_URL=redis://127.0.0.1:62962/0` Celery dispatch and Redis ping/queue check; `docker stop image-automl-valkey-check` | Container started and stopped successfully. Redis `PING` returned true, Celery dispatch returned a task ID, and the `celery` queue length became 1. No worker consumed the task; no hosted data was touched. |

The processing contract is durable and browser-independent at the database/API boundary. Start Processing returns a safe 503 until the owner approves the worker dependency installation and supplies a Valkey broker URL. Provider adapters, legal-license filtering, SSRF-safe downloads, image validation, deduplication, leakage-aware splits, ETL/EDA persistence, and worker execution remain blocked behind that worker/provider implementation; no dataset or training work is claimed.

### Wizard completion pass (2026-12-18)

| Command or check | Observed result |
| --- | --- |
| Owner-approved `npm install --save-exact --workspace apps/web @tanstack/react-query@5.108.7 --ignore-scripts --no-audit --no-fund --cache .npm-cache --script-shell=powershell` | Exit 0: 2 packages added; no scripts, audit, funding, or deployment actions. |
| Disposable `image-automl-wizard-connected` Postgres 17: bootstrap, `alembic upgrade head`, bounded test login, `postgres_wizard_rls.sql` | Exit 0: migration reached head and output `WIZARD RLS PASS: two owners, draft writes, status denial, class isolation`. |
| `TEST_DATABASE_URL=postgresql+psycopg://wizard_api_login@127.0.0.1:58259/postgres` plus test-only `TEST_DATABASE_ADMIN_URL=postgresql+psycopg://postgres@127.0.0.1:58259/postgres`; `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_wizard_postgres.py` | Exit 0: 1 connected two-user wizard test passed; one existing Starlette/httpx deprecation warning. Admin URL was used only by the fixture to seed/remove temporary Auth rows; application requests used the bounded login. |
| `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_wizard_schemas.py apps/api/tests/test_ai_analysis.py` | Exit 0: schema and mocked Gemini checks passed (12 AI checks after the adapter review; wizard schema checks included in the isolated pass). No live Gemini request was made. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\tsc.cmd --noEmit --pretty false` | Exit 0. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\eslint.cmd .` | Exit 0. |
| `Set-Location apps/web; node --experimental-strip-types --test tests/validation.test.mjs tests/auth.validation.test.mjs tests/recovery-cookie.test.mjs tests/dashboard.client.test.mjs` | Exit 0: 13 tests passed. |
| `Set-Location apps/web; ..\\..\\node_modules\\.bin\\next.cmd build` | Exit 0: production build compiled, typechecked, generated 12 static pages, and included `/dashboard/projects/new`. |

The wizard is now locally connected across Next.js, FastAPI, Postgres/RLS, and mocked Gemini contracts. Start Processing intentionally returns a truthful unavailable response until the processing worker contract exists. Live Gemini, hosted Supabase, email/OAuth, browser E2E, and independent Security/QA review of this wizard remain release gates. The disposable database was not used for hosted data.

- Database: `apps/api/alembic/versions/20261214_0002_projects_preferences.py`; local RLS test `apps/api/tests/postgres_projects_rls.sql`.
- API: `apps/api/app/core/database.py`, `project_data.py`, `preferences_data.py`; `apps/api/app/api/v1/profile.py`, `projects.py`, `preferences.py`; `apps/api/app/schemas/profile.py`, `projects.py`, `preferences.py`; `apps/api/app/main.py`; tests `apps/api/tests/test_dashboard_contract.py`, `test_dashboard_postgres.py`.
- Web: `apps/web/src/lib/dashboard/**`, `apps/web/src/components/dashboard/**`, `apps/web/src/app/dashboard/**`, `apps/web/src/components/site-chrome.tsx`, `apps/web/src/app/layout.tsx`, `apps/web/tests/dashboard.client.test.mjs`, `apps/web/package.json` (test script only; TanStack is not installed).
- Documentation: `README.md`, `project_initial_testing.md`.

### Export and report wiring check (18 December 2026)

| Actual command or check | Observed result |
| --- | --- |
| Read `apps/api/app/main.py`, `apps/api/app/api/v1/exports.py`, and `apps/api/pyproject.toml` | Export router exists. The working copy of `main.py` had duplicate import/include lines when inspected; it was reduced to one import and one registration. The optional `exports` extra now pins `onnx==1.18.0`, `onnxruntime==1.22.1`, and `reportlab==4.4.3`. |
| `apps/api/.venv/Scripts/python.exe` importlib metadata check | Observed installed versions: ONNX `1.18.0`, ONNX Runtime `1.22.1`, ReportLab `4.4.3`. This check does not establish the install command or a hosted deployment. |
| `apps/api/.venv/Scripts/python.exe` `tomllib` parse of `apps/api/pyproject.toml` | Parsed the optional `exports` list with exactly those three pinned versions. |
| `apps/api/.venv/Scripts/python.exe` import of `app.main`, count of `_IncludedRouter.original_router is exports.router` | Exit 0: `exports_router_includes 1`. An initial inspection command tried to read `.path` from FastAPI's `_IncludedRouter` and failed with `AttributeError`; the corrected identity check passed. |
| `apps/api/.venv/Scripts/python.exe -m py_compile apps/api/app/main.py apps/api/app/api/v1/exports.py` | Exit 0; no syntax errors. |
| `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_exports.py` | Exit 0: 1 passed, 2 PyTorch legacy ONNX exporter deprecation warnings. The test used a small reference model, not a trained user model. |
| `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_exports.py apps/api/tests/test_model_dashboard.py apps/api/tests/test_evaluation.py apps/api/tests/test_ml_registry.py` | Exit 0: 9 passed, 2 PyTorch legacy ONNX exporter deprecation warnings. |
| `git diff --check -- apps/api/app/main.py apps/api/pyproject.toml` | No whitespace errors; Git emitted LF/CRLF warnings. |

An earlier connected wizard test attempt failed during fixture setup because the bounded `wizard_api_login` cannot insert `auth.users`. The test fixture was then given a separate disposable test-only admin URL for seeding and cleanup. The later recorded wizard run passed one two-user connected test; the application requests continued to use the bounded login. Export code remains local contract work: a real trained model, private artifact storage and worker delivery are still required for user downloads and reports.

### Playground backend and disposable migration (18 December 2026)

The existing backend specialist owned `apps/api/app/playground.py`, `apps/api/app/api/v1/playground.py`, `apps/api/tests/test_playground.py`, migration `apps/api/alembic/versions/20261218_0008_playground.py`, and router wiring in `apps/api/app/main.py`. The frozen blueprint's playground and retention passages were rechecked. No frontend file, hosted service, model artifact, or upload archive was changed by this specialist.

| Actual command or check | Observed result |
| --- | --- |
| Read existing model registry, checkpoint, artifact and evaluation migrations, dashboard reader, auth dependency, and RLS connection helper | Identified owner-scoped ready ONNX metadata and verified-subject transaction roles. `python-multipart` was absent; the route accepts a bounded raw JPEG/PNG request body without adding a dependency. Pillow was available at `13.0.0`. |
| `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_playground.py` from `apps/api` | Exit 0: 3 focused tests passed for image type/corruption/size rejection, protected route, cleanup on inference failure, bounded prediction response, and feedback validation. One existing Starlette/httpx TestClient deprecation warning. These route tests use mocks for artifact lookup and model inference. |
| `apps/api/.venv/Scripts/python.exe -m py_compile app/playground.py app/api/v1/playground.py app/main.py alembic/versions/20261218_0008_playground.py` from `apps/api` | Exit 0: no syntax errors. |
| `DATABASE_URL=postgresql+psycopg://postgres@127.0.0.1:56510/postgres; apps/api/.venv/Scripts/alembic.exe -c alembic.ini upgrade head` from `apps/api` | Exit 0 against the already-running disposable loopback `image-automl-processing-check` Postgres container. No hosted database was touched. |
| `docker exec image-automl-processing-check psql -U postgres -Atc "SELECT version_num FROM alembic_version; SELECT relname || ':' || relrowsecurity FROM pg_class WHERE oid IN ('public.predictions'::regclass, 'public.prediction_feedback'::regclass) ORDER BY relname; SELECT count(*) FROM pg_policies WHERE schemaname='public' AND tablename IN ('predictions','prediction_feedback');"` | Exit 0: head `20261218_0008`; `prediction_feedback:true`, `predictions:true`; 9 policies. |
| `git diff --check --` on the playground source, test, migration and main entrypoint | No whitespace errors; Git emitted an LF/CRLF warning for `main.py`. |

The API validates a single image in memory, resolves only a recorded owned artifact beneath a configured private storage root, verifies its size/checksum, and uses CPU ONNX Runtime. The new tables record prediction scores and feedback, with no image bytes. The 0.70 warning threshold is a heuristic and does not establish calibration or out-of-distribution detection. A trained ready artifact, storage root, worker integration, hosted Supabase session, and connected inference/feedback test against a real model are still missing; the local route tests and disposable migration do not establish live user inference.

### VIORA robot companion integration

Prompt 15 was adapted to use the owner-supplied VIORA character. The web app now uses the GLB model at `apps/web/public/robot/viora.glb`, the copied animation catalog, and exact dependency versions already locked by the VIORA project. `VioraCompanion` is mounted through shared `SiteChrome` for public and authenticated layouts. It provides a fixed accessible dock, page welcome reaction, manual wave/dance/nap reactions, reduced-motion and hide controls stored in browser local storage, and consumes the existing `viora:event` signal. Processing status changes emit events. It does not poll services, play audio, track users, or claim training status beyond actual processing responses. Roaming, tips, account-synced preferences, and full event coverage remain pending.

| Actual command or check | Observed result |
| --- | --- |
| Read `VIORA/PROGRESS.md`, `VIORA/catalog.json`, `VIORA/app/controller.ts`, `VIORA/app/reactions.ts`, `VIORA/validation.txt`, and Prompt 15 | Confirmed the owner-supplied design, GLB, animation clips/events, standalone prototype, and documented limitations. |
| Inspect web package and VIORA lockfile | Web lacked Three.js/React Three Fiber. Owner approved exact versions `@react-three/fiber@9.8.2`, `three@0.187.0`, `@types/three@0.187.0`. |
| Install dependencies and copy model/catalog | Exact versions added to the web package. GLB copied to `apps/web/public/robot/viora.glb`. |
| `..\..\node_modules\.bin\tsc.cmd --noEmit --pretty false` from `apps/web` | Exit 0 after fixing two TypeScript catalog inference issues. |
| `node --experimental-strip-types --test tests/validation.test.mjs tests/auth.validation.test.mjs tests/recovery-cookie.test.mjs tests/dashboard.client.test.mjs` from `apps/web` | Exit 0, 13 tests passed. The first npm wrapper invocation exited 1 without diagnostics; direct Node test command passed. |
| `..\..\node_modules\.bin\next.cmd build` from `apps/web` | Initial run compiled but failed type checking on catalog inference. After the fix, rerun exited 0. All listed routes generated or compiled successfully. |
| Local `Invoke-WebRequest` GET `/` and HEAD `/robot/viora.glb` against `http://127.0.0.1:3000` | Exit 0, homepage HTTP 200 and model asset HTTP 200 with `model/gltf-binary` content type. |

Browser visual/mobile QA, live WebGL animation playback, reduced-motion behavior, performance under mobile constraints, and processing event interaction remain unverified. The VIORA progress notes disclose unfinished model detail and possible motion clipping/foot sliding.

### Prompt 16 PWA and in-app notifications

Implemented a Next.js web manifest, service worker with a versioned offline shell, an offline page, and public-only caching. The service worker does not intercept authenticated dashboard pages, auth routes, or the same-origin dashboard API. Activation removes previous `image-automl-shell-*` caches. The authenticated notification inbox provides paginated listing, unread count, individual mark-read, mark-all-read, and explicit capabilities. RLS is owner-scoped. No notification producer, push subscription, VAPID keys, email delivery, or worker delivery is connected. No private summaries/drafts/preferences are cached in IndexedDB, and account-switch offline behavior beyond public-only cache is not implemented.

| Actual command or verification | Observed result |
| --- | --- |
| Read Prompt 16, AGENTS.md, current frontend notification/PWA code | Confirmed no pre-existing manifest or service worker; notification page was a pending placeholder. `pdftotext` is unavailable, so the frozen PDF was not extracted during this task. |
| Backend `pytest -q tests/test_notifications.py` from `apps/api` | Exit 0: 2 passed, 1 existing Starlette/httpx deprecation warning. Tests cover authenticated subject forwarding, not database RLS integration. |
| Backend `py_compile` of notification API/migration | Agent reported exit 0. |
| Migration `20261218_0010` on disposable Postgres | Agent reported migration applied with 3 RLS policies. A rolled-back subject test observed owner count 1, other-user count 0, and owner mark-read update 1. No hosted database was touched. |
| Frontend `tsc --noEmit --pretty false` and focused ESLint for manifest, bell, list, SiteChrome | Exit 0 after notification endpoints were aligned and UI mutation errors were made visible. |
| Frontend `next build` from `apps/web` | Exit 0. `/manifest.webmanifest`, `/offline`, notification/dashboard routes compiled. |
| Read-only security review of service worker and notification paths | Found broad earlier service-worker caching could retain authenticated dashboard HTML, plus notification endpoint mismatches. Fixed by public-route allowlist, cache-version bump and purge, and matching API methods/paths. Reviewer confirmed the cache, summary, and mark-read findings resolved. Database-level cross-user RLS tests remain outstanding. |

PWA installability remains incomplete because the manifest has no icons and there is no install prompt/manual install UI. Owner must provide approved 192px, 512px, maskable 512px, and Apple 180px icons and real-device install/push tests. Automatic notification event creation is false in the API capabilities response. Web Push and email remain unavailable pending subscription tables, VAPID configuration, worker delivery, and owner-approved email configuration.

### Prompt 17 administration and system monitoring

Added a read-only admin overview at `/api/v1/admin/overview`. The endpoint uses verified Supabase identity, then calls a fixed SECURITY DEFINER aggregate that rechecks the transaction-local verified subject against `user_roles`. The database function has an empty search path, is not executable by PUBLIC/anon/authenticated, and is granted only to the bounded API read role. The frontend admin page has a server-side role gate plus this API authorization. It shows actual counts for profiles, non-tombstoned projects, all processing jobs, and notifications. Worker health is labeled `Not monitored` because there is no heartbeat monitor. User suspension, job controls, CPU/memory/queue telemetry, provider usage, model analytics, audit logs, and settings are unavailable and shown as such.

| Actual command or verification | Observed result |
| --- | --- |
| Read Prompt 17, AGENTS.md, profile/auth/database patterns and existing admin page | Existing admin page was a placeholder gated by own profile role; no admin overview API existed. |
| Backend `pytest -q tests/test_admin.py` from `apps/api` | Exit 0: 2 passed, 1 existing Starlette/httpx TestClient deprecation warning. Tests mock the aggregate DB connection and cover missing auth, normal-user rejection, counts, and private no-store response. |
| Backend `py_compile` of admin core/router/schema/main/migration | Exit 0. |
| Migration `20261218_0011` on disposable Postgres | Backend agent reported migration applied. Function execute grant was present for `image_automl_api` and absent for `authenticated`; a rolled-back query returned no row for a normal user and counts after test-only admin role provisioning. No hosted database was touched. This was a manual disposable check, not a committed automated integration test. |
| Frontend `tsc --noEmit --pretty false` and ESLint on admin page/component/proxy | Exit 0. |
| Frontend `next build` from `apps/web` | Exit 0, including `/dashboard/admin`. |
| Independent read-only security review | Initial review found a missing proxy allowlist and an incorrect frontend response shape. Both were fixed. Reviewer confirmed proxy, response fields, role checks, and `Not monitored` worker status align. Direct PostgreSQL regression tests for SECURITY DEFINER behavior under admin, normal, and anon roles remain outstanding. |

The admin function statement timeout is 2 seconds and API database errors return safe service errors. Counts are not time-filtered. There is no documented definition for active-user counts, quotas, host telemetry, provider accounting, or workload analytics because those data are not currently collected. Owner must provision the initial admin role through the approved trusted database process before the page is usable.

### VIORA automatic companion controls (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Read `VIORA/PROGRESS.md`, Prompt 15, `apps/web/src/components/robot/viora-companion.tsx`, and `robot.css` | Existing integration exposed an expandable menu with manual animation, pause, roaming, playful, tips, and hide controls. |
| Updated `apps/web/src/components/robot/viora-companion.tsx` and `apps/web/src/components/robot/robot.css` | Removed the user-facing control menu and restore button. Added one accessible dismiss cross positioned over the head. Dismissal is held in React state and returns after a page reload. Automatic page, event, inactivity, cursor, scroll, and roaming behavior remains active. |
| `tsc.cmd --noEmit --pretty false` from `apps/web` | Exit 0. |
| `node --experimental-strip-types --test tests/validation.test.mjs tests/browser.test.mjs` from `apps/web` | 5 of 6 tests passed. The existing storage-blocked theme test failed with `null !== 'dark'`, unrelated to the VIORA files. |
| `git diff --check -- apps/web/src/components/robot/viora-companion.tsx apps/web/src/components/robot/robot.css` | No whitespace errors after removing the final blank line. |

### VIORA event and gesture coverage extension (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated `apps/web/src/components/robot/viora-controller.ts` | Added mappings for requirements editing, architecture selection, comparison, reports, authentication starts and successes, password strength, training failure, and cancellation. Existing catalog accessories remain clip-driven. |
| Updated `apps/web/src/components/robot/viora-companion.tsx` and `robot.css` | Added automatic form/status observation, direct head/hand/chest/feet/double-tap reactions, and password-entry eye closure. The dismiss cross remains the only visible VIORA control. |
| `tsc.cmd --noEmit --pretty false` from `apps/web` | Exit 0. |
| `git diff --check -- apps/web/src/components/robot/viora-companion.tsx apps/web/src/components/robot/viora-controller.ts apps/web/src/components/robot/robot.css` | No whitespace errors. |
