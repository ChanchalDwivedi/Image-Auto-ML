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

The custom skills contain instructions only. The `playwright` wrapper uses unpinned `npx --yes --package @playwright/cli`, which could download software; it was not executed. The Vercel web-design skill's redistribution license was not verified, so it was not copied into this project. Upstream `main` commits for the reviewed external skill repositories were verified later and recorded in the registry. External skills remain user-level dependencies and no third-party skill files are redistributed. Project-license selection is deferred until source distribution is planned. Future implementation still needs the Module 0 prerequisite inventory and approval for any installation, spending, destructive action, commit, push, or deployment.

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

### Skill upstream commit verification (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| `git ls-remote https://github.com/vercel-labs/agent-skills.git refs/heads/main` | Exit 0. Verified upstream `main` commit `18e8440f8e9eebe072fe1617bf19af957e942a97`. |
| `git ls-remote https://github.com/supabase/agent-skills.git refs/heads/main` | Exit 0. Verified upstream `main` commit `c9be0e931b7930f7d02126d04774d904c381e7d7`. |
| `git ls-remote https://github.com/openai/skills.git refs/heads/main` | Exit 0. Verified upstream `main` commit `49f948faa9258a0c61caceaf225e179651397431`. |
| Read `docs/skill_registry.md` and repository root | Upstream commit references were recorded in the registry. External skills remain user-level dependencies and no third-party skill files are redistributed. No project `LICENSE`, `COPYING`, or `NOTICE` file exists; project-license selection is deferred until source distribution is planned. |

### Supplied illustration and logo asset integration (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Inventory `Illustration/` and `Logo/` | Found 28 supplied PNG assets, including state illustrations and logo/icon variants. The original folders were preserved. |
| Copy supplied assets to `apps/web/public/illustrations/` and `apps/web/public/brand/` | Copied all supplied illustrations with web-safe filenames. Copied favicon, application icon, maskable icon, monochrome variants, standalone logo, and standalone symbol. |
| Updated layout, manifest, header, footer, auth shell, auth pages, not-found, error, offline, projects-empty, notifications-empty, and global styles | Logo is used in site chrome and metadata. PWA icons are populated. Relevant supplied illustrations are used for auth and state screens. |
| `tsc.cmd --noEmit --pretty false` from `apps/web` | Exit 0. |
| `next.cmd build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |
| `git diff --check` on asset integration files | No whitespace errors. |

### SVG asset counterparts (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Generated SVG counterparts for all supplied PNG assets in `apps/web/public/brand/` and `apps/web/public/illustrations/` | 35 SVG files generated. Each SVG preserves the original PNG exactly through a relative `<image>` reference. Original PNGs remain available for PWA compatibility and fallback use. |
| Updated visible site and state references from PNG to SVG | Header, footer, favicon metadata, auth states, error/offline states, projects empty state, and notifications empty state now use SVG URLs. Manifest install icons remain PNG for broad platform compatibility. |
| Local asset requests for `/brand/standalone-symbol.svg`, `/brand/favicon.svg`, `/illustrations/login.svg`, and `/illustrations/no-projects.svg` | HTTP 200 with `image/svg+xml`. |
| `tsc.cmd --noEmit --pretty false` and `next.cmd build` from `apps/web` | Both exited 0. |

The SVG files are fidelity-preserving wrappers, not traced vector redraws. They embed the original PNG bytes directly so browser rendering does not depend on a relative nested asset request. A true vector trace would alter the detailed supplied illustrations and requires a separate design decision.

### Transparent logo and broader illustration placement (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Inspect supplied logo alpha channels | Logo PNGs had opaque white corners. The supplied monochrome-dark PNG was entirely white and could render as a white square. |
| Process public logo copies and regenerate SVGs | White backgrounds were removed from public logo copies while original source files remained unchanged. The monochrome-dark public variant was rebuilt as a transparent white mark from the supplied monochrome-light mark. SVGs were regenerated with embedded transparent artwork. |
| Updated state placements | Supplied SVG illustrations are now used across site chrome, auth, error, offline, dashboard loading, project empty/access states, model states, assistant empty state, notifications empty state, and export waiting state. |
| `tsc.cmd --noEmit --pretty false` and `next.cmd build` from `apps/web` | Both exited 0. |
| `git diff --check` on source and testing record | No whitespace errors. |

### Global floating assistant launcher (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated `AssistantLauncher`, `SiteChrome`, dashboard navigation, and global styles | Assistant is available as a fixed floating button on public and authenticated pages. The separate dashboard sidebar link was removed. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### ClasViora hero typewriter identity (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated `HeroMedia` and `HomeHero` | The full hero video now carries the site name `ClasViora` as an automatic typewriter animation that writes, pauses, deletes, and repeats. |
| Reduced-motion handling | Users who request reduced motion receive the complete name without the typing loop. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Features card flow and illustration treatment (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated `FeaturesSection` and homepage styles | Desktop now shows four feature cards per row, with three at intermediate widths and one on mobile. Supplied illustrations are visible inside each card with hover/focus lift and accent rules. |
| Preserved existing feature content and brand tokens | No feature copy or approved color tokens were replaced. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Six-feature homepage scope (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Reduced `FeaturesSection` to the requested six items | AI requirement analysis; Image collection; Dataset validation and preparation; Automated model training; Model evaluation; Model exports. |
| Updated heading and visual treatment | Section heading is now “Features”. Decorative illustration background was removed; each card keeps a supplied SVG illustration with transparent presentation. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Radial How It Works workflow (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated workflow labels in `site-data.ts` | Uses the requested nine titles: Describe your classes; Analyze requirements; Collect images; Validate images; Prepare dataset; Train models; Compare results; Test predictions; Export model. |
| Updated `WorkflowSection` and responsive CSS | Desktop uses a central Image AutoML hub with connected radial step cards. Tablet/mobile fall back to an ordered card flow for readability. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Ordered workflow cards with hover descriptions (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Reworked `WorkflowSection` markup and styles | Steps now render in explicit numeric order. Desktop uses a three-column sequence with directional connectors, tablet uses two columns, and mobile uses one column. |
| Simplified step content | Only the number, icon, and main title are visible by default. The existing description appears as a hover/focus tooltip. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Radial workflow reference match (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated `WorkflowSection` structure | Desktop now uses a central circular “How it works” hub, curved ring treatment, and numbered cards arranged around the hub in sequence. |
| Responsive fallback | Tablet and mobile retain the same ordered cards in a readable grid/column layout. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Client-facing copy confidentiality pass (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Reviewed homepage workflow tooltips, feature descriptions, FAQ, documentation, privacy, terms, cookies, and profile copy | Removed provider names, internal implementation names, framework/export terminology, and service-specific logic from client-facing descriptions. Replaced them with outcome-focused language. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |

### Architecture illustration card UI (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Inspected updated `apps/web/public/illustrations/Architectures/` assets | Found five updated architecture PNGs and regenerated matching transparent-preserving SVG wrappers. |
| Updated `ArchitecturesSection` | Architecture cards now use a split image-and-information layout inspired by the supplied reference, with responsive single-column behavior on small screens. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |
| `git diff --check` | No whitespace errors. |

### Reference-led public UI composition (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Reviewed the supplied desktop reference as a layout template | Preserved existing content and color tokens; used the reference for page rhythm, compact panels, headings, navigation, and illustration placement only. |
| Updated shared `ContentPage`, public informational pages, and `HeroMedia` | About, Contact, Documentation, Privacy, Terms, Cookies, and the homepage hero now use supplied illustration assets in dedicated layout slots. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Header, theme selector, floating chatbot, and footer finalization (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated public navigation | Header now contains Home, Features, How It Works, Architectures, and Projects. About, Contact, Showcase, FAQ, Supported Architecture wording, and Get Started were removed from the main navigation. |
| Updated theme handling and selector styles | System remains an available option but resolves to light mode. Theme option text/background colors now follow the active theme, including dark mode. |
| Updated floating assistant control | The floating chatbot trigger now displays only the message icon while retaining an accessible label and open/close behavior. |
| Redesigned `SiteFooter` | Added four-column Product, Resources, Legal, and brand sections with dynamic copyright year and responsive layout. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |
| `git diff --check` | No whitespace errors. |

### Light/dark-only theme selection (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Updated public and dashboard theme selectors | Removed the System option. Light and Dark are the only visible choices, and Light is the default/fallback. Legacy stored or server `system` values are normalized to Light. |
| Updated documentation and cookie wording | User-facing text now describes light/dark preferences with light as the default. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Remote guest demo video (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Replaced the browser-only guest form in `GuestDemo` | The homepage demo section is now an informational remote video player. It does not collect or submit project inputs. |
| Added remote URL handling | `NEXT_PUBLIC_DEMO_VIDEO_URL` supports YouTube, Vimeo, and direct video URLs. Until configured, a clear “Demo video coming soon” state is shown. |
| Updated homepage and policy/documentation copy | Links and copy now refer to the remote product walkthrough instead of a local guest form. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |

### Homepage template execution (18 December 2026)

| Actual command or verification | Observed result |
| --- | --- |
| Reviewed the six supplied homepage template images | Treated them as layout references only. Existing product copy, brand colors, and supplied illustration assets remain the source of truth. |
| Updated `FeaturesSection` | Features now use a three-column desktop grid with supplied illustration reveals on card hover/focus. |
| Updated `WorkflowSection` styling | Workflow now uses a three-column desktop path suitable for the supplied nine-step flow. |
| Updated `ArchitecturesSection` | Architecture cards use centered three-column layout and supplied illustration reveals on hover. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `npx next build` from `apps/web` | Exit 0. All application routes compiled and generated successfully. |
## Demo video CTA frame

- Replaced the demo fallback's illustration treatment with a CSS video-frame preview and play affordance.
- Kept configured remote video playback unchanged; the preview is used only when no remote URL is configured.
- Validation pending because the shell helper was unavailable in this session.

## Header navigation cleanup

- Removed Get Started, How It Works, and Architectures from desktop and mobile navigation.
- Preserved the homepage sections and Projects route.
- TypeScript check: npx tsc --noEmit --pretty false (passed).
## Demo video call-to-action card

- Updated the no-URL demo state to a compact split CTA: product-demo copy and action on the left, a CSS video frame with play affordance on the right.
- No illustration asset is used in this CTA. Configured YouTube, Vimeo, or direct video URLs still render as the actual player.
- `npx tsc --noEmit --pretty false`: passed.
- `git diff --check`: passed (only existing line-ending warnings).
## Hero typewriter cursor correction

- The caret now follows only the currently visible text instead of sitting after hidden characters.
- The typewriter loop still reveals and removes characters, and the reduced-motion path remains instant.
- `npx tsc --noEmit --pretty false`: passed.
## Hero video-only presentation

- Removed the fallback CTA, helper copy, and status banner from the hero.
- Hero now presents only the CLASVIORA typewriter overlay over the background video.
- YouTube/Vimeo embeds use autoplay, mute, loop, and hidden controls; direct videos use autoplay, mute, loop, and no controls.
- `npx tsc --noEmit --pretty false`: passed.
## Illustration refresh audit

- Audited all illustration references across public pages, authentication, dashboard states, assistant, and architecture cards.
- Regenerated missing transparent SVG counterparts for every current public illustration PNG; architecture SVG references remain in place.
- Verified every `/illustrations/*.svg` source reference resolves to a file under `apps/web/public`.
- `npx tsc --noEmit --pretty false`: passed.
## Website readiness audit

- Direct `npx tsc --noEmit --pretty false` passed.
- Unit/contract tests passed: 13 tests.
- Production `next build` completed and generated all listed routes.
- `npx eslint .` fails on `hero-media.tsx` (`react-hooks/set-state-in-effect`); 24 additional warnings remain, mainly unoptimized `<img>` elements plus unused/dependency warnings.
- Browser E2E, hosted Supabase flows, SMTP, Google OAuth, production redirects, video hosting, API/worker deployment, and real model-training data were not verified.
- No Dockerfile, Compose file, Caddyfile, or CI workflow was found in the repository during this audit.
## Lint gate remediation

- Fixed the reduced-motion typewriter effect so state is scheduled asynchronously instead of synchronously inside the effect.
- Removed unused playground model state and unused home-section import.
- Memoized comparison rows to stabilize the sorting hook dependency.
- `npx eslint .`: 0 errors, 21 warnings (all image optimization warnings for existing `<img>` usage).
- `npx tsc --noEmit --pretty false`: passed.
- Frontend tests: 13 passed.
- `npx next build`: passed.
## Image optimization cleanup

- Added a shared `Illustration` wrapper around `next/image` for local illustrations and blob previews.
- Converted homepage, architecture, auth, content, dashboard state, assistant, error, offline, header, and footer images.
- `npx eslint .`: passed with 0 errors and 0 warnings.
- `npx tsc --noEmit --pretty false`: passed.
- Frontend tests: 13 passed.
- `npx next build`: passed.
## Floating chatbot visual redesign

- Redesigned the open assistant panel as a rounded, soft-gradient workspace inspired by the supplied reference.
- Added a welcome heading, four suggested prompt chips, and a pill-shaped composer with add and microphone affordances.
- Prompt chips now populate the composer without adding new backend behavior; existing safe unavailable-service handling remains.
- Preserved the icon-only floating launcher and workspace/public access behavior.
- `npx eslint .`: passed.
- `npx tsc --noEmit --pretty false`: passed.
- `npx next build`: passed.
## Authentication readiness kickoff

- Added `apps/web/.env.example` with browser-safe Supabase, canonical site, recovery secret, API origin, and demo-video keys.
- Added `docs/supabase-live-verification.md` with the hosted Auth, SMTP, Google OAuth, redirect, migration, and two-account RLS checklist.
- Local API auth/profile run: 7 passed, 5 PostgreSQL-dependent cases skipped; no hosted Supabase result claimed.
## Registration diagnosis

- Read-only request to the configured Supabase Auth settings endpoint returned HTTP 200.
- Signup is enabled (`disable_signup=false`).
- Email provider is enabled and email confirmation is enabled (`mailer_autoconfirm=false`).
- Google provider is enabled.
- Local environment keys are present, but `AUTH_RECOVERY_SIGNING_SECRET` is only 18 characters and must be replaced with a random value of at least 32 characters for recovery flows.
- No account was created during diagnosis; live registration still requires restarting the dev server after `.env.local` changes and testing with a fresh email address.
## Registration endpoint check

- `http://127.0.0.1:3000/register` returned HTTP 200 and contains the registration form.
- Supabase Auth settings endpoint returned HTTP 200 with signup enabled, email enabled, Google enabled, and confirmation required.
- Deliberately invalid signup input returned the expected HTTP 400 `validation_failed` response; no account was created.
- A real successful signup was not attempted because it would create an external account and requires a test email controlled by the owner.
## Registration diagnostics

- Registration now shows the exact Supabase error in development only; production retains the generic safe message.
- This distinguishes invalid redirect configuration, duplicate accounts, rate limits, and provider failures without weakening production error handling.
- TypeScript and ESLint passed after the change.
## Supabase authentication foundation verification

- Environment keys checked without printing values: all required web keys are present; publishable key length 46, legacy anon key length 208, site URL present, API origin present, recovery secret length 64.
- Sensitive files are ignored by Git: `apps/web/.env.local` via `.gitignore:9` and `apps/api/.env` via `.gitignore:8`.
- Supabase Auth settings request returned HTTP 200. Signup is enabled, email auth is enabled, Google is enabled, and `mailer_autoconfirm=false` (confirmation required).
- Local registration page returned HTTP 200 and contained the registration form.
- Generated callback URLs were `http://127.0.0.1:3000/auth/callback?type=email&next=%2Fdashboard` and `http://127.0.0.1:3000/auth/callback?type=recovery`; callback error handling returned the expected 307 redirects to safe internal routes.
- The Next.js dev server predated the environment update, so only the local dev server was restarted. Registration page remained available after restart.
- Authentication lint and validation tests passed: 6 tests passed, 0 failed; no signup, resend, recovery, or email request was triggered.
- Live email delivery, SMTP, Google consent completion, session revocation timing, and hosted two-account RLS remain unverified by design.
## Resend SMTP / live authentication foundation preflight

- Environment keys checked without exposing values: all required web keys present; recovery secret length 64.
- `apps/web/.env.local` is Git-ignored; `.env.example` remains an untracked template by design.
- Supabase Auth settings endpoint returned HTTP 200; signup enabled, email enabled, Google enabled, confirmation required.
- Local registration page returned HTTP 200 with the registration form present.
- Relevant auth lint passed; authentication tests passed: 6 passed, 0 failed.
- No signup, resend, recovery, or other email request was triggered.
- SMTP credential configuration and Resend delivery logs are not exposed through the publishable Auth settings endpoint and require dashboard/manual verification.
- Controlled live registration is paused until the owner supplies the authorized Resend test email address and confirms it may be used once.
## API startup / profile 503 diagnosis

- Uvicorn starts successfully on `127.0.0.1:8000` and `/health` returns HTTP 200.
- Unauthenticated `/api/v1/profile` correctly returns HTTP 401.
- The API shell has none of `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_JWT_AUDIENCE`, `API_ALLOWED_HOSTS`, `DATABASE_URL`, or `VALKEY_URL` set.
- `apps/api/.env` is missing; FastAPI reads environment variables directly and does not load the web `.env.local` automatically.
- Authenticated profile requests therefore cannot reach the configured database/auth boundary and may return HTTP 503 until the API environment is supplied.
## Controlled Resend registration attempt

- Authorized address: `dwivedichanchal1@gmail.com`.
- Exactly one signup request was sent using a randomly generated in-memory temporary password; the password was not printed, persisted, or committed.
- Supabase response: success; user ID returned; email remained unconfirmed; no session was created.
- Email delivery and link opening now require manual confirmation by the owner. No retry was performed.
## Confirmation email delivery investigation

- No additional email request was made.
- Supabase Auth settings remain reachable (HTTP 200); signup enabled, email enabled, and confirmation required.
- No Resend API key, SMTP credential, or Supabase Management API token is stored in the project, so delivery/log APIs cannot be queried locally without exposing or adding credentials.
- The application callback and signup configuration remain unchanged; the prior signup returned success with an unconfirmed user.
- Delivery investigation is blocked on dashboard evidence from Supabase Auth Logs and Resend Logs.
## Stage 4 — Database integration, RLS, and API security

- Added safe local `.env` loading for FastAPI and Alembic; explicit process environment values remain authoritative. Pytest is isolated from developer credentials/host allowlists.
- Verified `apps/api/.env` keys without exposing values: Supabase URL/key, JWT audience, allowed hosts, and database URL are set; Valkey remains empty/deferred.
- Verified `apps/api/.env` is Git-ignored.
- SQLAlchemy/Psycopg session-pooler connectivity passed: `SELECT 1` returned successfully.
- Hosted database initially had zero public application tables, no `alembic_version`, and zero Auth users. No existing project/user data was present to preserve.
- Applied Alembic migrations non-destructively through `20261218_0011` (head). Hosted `alembic_version` now reports `20261218_0011`; 19 public tables, 26 foreign keys, 150 check constraints, and 40 indexes are present.
- Verified RLS enabled on every application table; 66 public policies present. Runtime roles `image_automl_api` and `image_automl_api_write` exist as `NOLOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`.
- Restarted local Uvicorn after the loader change; `/health` returned 200 and unauthenticated `/api/v1/profile` returned 401.
- Backend regression suite: 46 passed, 7 skipped, 3 dependency warnings.
- Hosted authenticated profile, two-account RLS, user profile creation/update, and admin authorization remain blocked until a confirmed test account and dedicated least-privilege API login are available.
- Important security finding: the current session-pooler `DATABASE_URL` connects as `postgres`; replace it with the dedicated runtime login before treating production API security as complete.
## 18 December 2026: approved prompts 1–17 completion audit

Scope: read-only audit against `AGENTS.md`, the frozen `Project summary.pdf` (Master Project Blueprint 2.1), approved prompts 1–17, current source, migrations, tests, README, and Git state. No implementation changes, installs, commits, pushes, deployment, or external writes were performed in this audit.

| Check/command | Observed result |
| --- | --- |
| `git status --short --branch` | On `main`; working tree already contains broad user changes and untracked branding/illustration/docs files. No reset or cleanup performed. |
| Bundled Python `pypdf.PdfReader('Project summary.pdf')` | 23 pages extracted successfully. Blueprint is a requirements baseline and explicitly says code, cloud, benchmarks, quotas, and conversion tests are not established by the document itself. |
| `npm run test --script-shell=powershell` | Exit 0; 13 frontend unit/contract tests passed. |
| `npm run lint --script-shell=powershell` | Exit 0. |
| `npm run typecheck --script-shell=powershell` | Exit 0. |
| `npm run build --script-shell=powershell` | Exit 0; Next.js production build compiled and generated the current public/auth/dashboard routes. |
| `apps/api/.venv/Scripts/python.exe -m pytest apps/api/tests -q` | Exit 0; 46 passed, 7 skipped, 3 warnings in 27.35s. Skips are dependency/hosted-service gates, not proof of live integration. |
| Source inspection of wizard, processing, worker, ML, export, playground, assistant, robot, PWA, notification, lifecycle, and admin modules | Confirmed the prompt matrix below. The creation page, training submission, export request, assistant UI send path, worker/data acquisition, push delivery, and full admin controls explicitly remain pending/unavailable. |

Overall finding: no prompt 1–17 is fully release-complete against the blueprint acceptance gates. Prompts 1–3 have the strongest implemented baseline; prompts 4–6 have substantial foundation/contracts; prompts 7–17 are partial or scaffolding until real connected services, artifacts, worker execution, and live security/device tests exist.

Changed files in this audit: `project_initial_testing.md` only.

## 19 December 2026: Module 01 agent configuration completion

Scope: approved Prompt 01 only. No application functionality, Supabase credentials, migrations, packages, external APIs, commits, pushes, or deployment were changed.

| Check/command | Observed result |
| --- | --- |
| Local runner probe: `Get-Location; Write-Output 'RUNNER_OK'; Get-Date -Format o` | Exit 0; runner available in `D:\Hackathon\Image Auto ML`. |
| `codex --version` | `codex-cli 0.179.0-alpha.5.1`. |
| `codex --strict-config -C <workspace> exec --help` | Exit 0; installed CLI exposes strict config, read-only/workspace-write sandbox selection, `--subagents`, `--no-subagents`, and `--ephemeral`. |
| Bundled Python `tomllib` assertion over `.codex/config.toml` and `.codex/agents/*.toml` | Exit 0; exactly eight unique roles, filename/name matches, each role has only recognized `name`, `description`, and `developer_instructions` fields, and `max_concurrent_threads_per_session = 2`. |
| Fresh `codex exec --strict-config --ephemeral --no-subagents --sandbox read-only ...` | Live session started with Codex `0.179.0-alpha.5.1`, `sandbox: read-only`; discovered all eight roles and cap 2. The model's optional Python parse failed because `python` is not on that fresh session's PATH; the parent bundled-Python assertion passed independently. No files changed. |
| Fresh `codex exec --strict-config --ephemeral --subagents --sandbox read-only ...` | Live delegation succeeded. Exactly one bounded `security_qa` review returned: role `security_qa`, 8 role files, no missing required fields, read-only by instruction, no modified files, no blockers. |
| `git diff -- AGENTS.md README.md .codex/config.toml`; `git status --short --branch` | Only Module 01 changes in those three files plus the existing user worktree changes. No unrelated application, database, credential, or migration changes were made by this module. |

Runtime limitation: the delegated review proved coordination and one read-only delegation under a read-only parent, but it did not attempt a write. A role TOML cannot enforce permissions; hard read-only behavior is controlled by the parent session sandbox. Three-agent saturation was not attempted; the configured cap of two is statically validated and documented.

Module 01 changed files: `.codex/config.toml`, `AGENTS.md`, `README.md`, and this record.

## 19 December 2026: Module 02 essential skills configuration audit

Scope: approved Prompt 02 only. No project blueprint, application code, database, migrations, credentials, packages, external skill files, commits, pushes, or deployment were changed.

| Check/command | Observed result |
| --- | --- |
| Local runner probe: `Get-Location; Write-Output 'RUNNER_OK'; Get-Date -Format o` | Exit 0; runner available in `D:\Hackathon\Image Auto ML`. |
| `codex --version`; `codex exec --help` | Codex `0.179.0-alpha.5.1`; strict-config, read-only sandbox, ephemeral sessions, and sub-agent toggles are available. |
| Project skill inventory and frontmatter inspection | Exactly two project-local skills exist: `automated-ml-pipeline` and `feature-completion-check`. Both have valid frontmatter, version `1.0.0`, and reference `AGENTS.md`, the frozen blueprint, and `project_initial_testing.md`. |
| External skill inventory and hashes | Six approved user-level skills are available: Vercel React, Vercel web design, Supabase Postgres, OpenAI security, OpenAI threat model, and OpenAI Playwright. Existing registry hashes, file counts, license notes, and script notes were checked. |
| `git ls-remote` for official repositories | Current `main` commits match the registry: Vercel `18e8440f8e9eebe072fe1617bf19af957e942a97`, Supabase `c9be0e931b7930f7d02126d04774d904c381e7d7`, OpenAI `49f948faa9258a0c61caceaf225e179651397431`. |
| External reference-path inspection | Installed reference directories and files exist for the audited Vercel, Supabase, and OpenAI skills. The initial broad Markdown-link scan produced parser false positives; direct directory inventory confirmed the referenced local files are present. |
| Playwright script inspection | `playwright_cli.sh` is Bash-oriented and invokes unpinned `npx --yes --package @playwright/cli playwright-cli`; it was not executed. Runtime use remains deferred pending a pinned Windows-compatible wrapper and owner approval for any install. |
| Fresh `codex exec --strict-config --ephemeral --no-subagents --sandbox read-only ...` activation test | `feature-completion-check` was discovered and selected alone. The fresh session reported name/version, required references, verification/reporting steps, and both project-local skill directories. No application code was inspected and no files changed. |
| Agent-to-skill mapping audit | All eight Module 01 agents are covered by the explicit mapping in `docs/skill_registry.md`; mappings are task-triggered and avoid default overlapping activation. Module 01's two-agent cap and parent-sandbox restrictions remain unchanged. |

Findings and decisions:

- No project-local skill needed recreation or functional changes.
- No external skill was installed or updated; existing approved user-level snapshots remain the least-risk option.
- The general Supabase skill remains intentionally deferred because the Postgres skill covers current schema/RLS work and broad guidance would add context without value at this stage.
- Vercel web-design redistribution licensing remains unclear, so it remains user-level only.
- Playwright remains deferred because its wrapper is unpinned and not Windows-native; no untrusted install was executed.
- Skill instructions do not override `AGENTS.md`, owner approvals, or the parent sandbox.

Module 02 changed files: `docs/skill_registry.md`, `README.md`, and this record. No agents, application files, credentials, migrations, or dependencies were changed.

## 19 December 2026: Module 03 public website completion

Scope: approved Module 03 public website, branding, asset integration and verification. Backend, database, credentials, migrations, deployment and paid services were not changed.

| Check/command | Observed result |
| --- | --- |
| Recursive inspection of `Logo/` and `Illustration/` | Source assets preserved. Inventory and placement mapping recorded in `docs/module-03-assets.md`. Missing horizontal logo, social preview and notification-specific assets recorded as unresolved gaps. |
| `npx eslint .` in `apps/web` | Exit 0; no errors or warnings. |
| `npx tsc --noEmit --pretty false` in `apps/web` | Exit 0. |
| `node --experimental-strip-types --test tests/validation.test.mjs tests/auth.validation.test.mjs tests/recovery-cookie.test.mjs tests/dashboard.client.test.mjs` | Exit 0; 13 passed, 0 failed. |
| `npx next build` in `apps/web` | Exit 0; production build generated public routes, `/robots.txt`, `/sitemap.xml` and no `/about` route. |
| Browser/IAB homepage smoke test at `http://127.0.0.1:3000/` | CLASVIORA branding, exact six features, five workflow steps, five architecture cards, ten FAQ items, reserved video frame, footer destinations and icon-only chat launcher were visible in the accessibility tree. |
| Browser/IAB interaction checks | FAQ opened one item; chat launcher opened its panel; contact page exposed exact `mailto:` and `tel:` destinations; `/about` showed the not-found page. |
| Browser/IAB responsive check at 320px | Initial overflow from header controls and VIORA canvas was fixed; final `document.documentElement.scrollWidth === clientWidth` check passed. |

### Module 03 status

Implemented: public content/branding refresh, supported architecture mapping, legal draft expansion, contact cards, route cleanup, system theme option, responsive overflow fixes, icon-only assistant launcher, sitemap/robots metadata and asset documentation.

Not verified: production HTTPS/domain, live authentication, backend training, provider acquisition, email delivery, real chatbot responses, production cookie consent requirements, legal review, deployment and real model metrics. Owner input remains required for the legal identity/jurisdiction, grievance contact, canonical production domain, social preview asset, later video source and an approved/licensed Space Grotesk font for PNG lockups.

## 19 December 2026: Module 03 horizontal logo asset completion

Scope: owner-authorized composition and integration of four horizontal CLASVIORA AI SVG lockups. Original logo assets, unrelated website functionality, backend, database and deployment were not changed.

| Check/command | Observed result |
| --- | --- |
| Local font availability inspection | No Space Grotesk files or matching Windows font registry entries found. No substitute font was used. |
| Derived transparent symbol generation | Two transparent symbol intermediates created from approved source PNGs; original `Logo/` files preserved. Corner alpha is 0 and alpha range is 0–255. |
| SVG asset inspection | Four SVG masters created with transparent root canvases, explicit Space Grotesk 700/500 declarations, exact brand name and tagline. |
| `npx eslint .` in `apps/web` | Exit 0. |
| `npx tsc --noEmit --pretty false` in `apps/web` | Exit 0. |
| Browser/IAB theme verification | Light theme displays horizontal-light; dark theme displays horizontal-dark. Footer theme-specific tagline asset loads when scrolled into view. |
| Browser/IAB responsive verification | At the 320px viewport, header logo width was reduced to the responsive lockup size; final document width check passed with no horizontal overflow. |
| Browser/IAB integration inspection | Header uses no-tagline lockup, footer uses tagline lockup, dashboard sidebar uses horizontal lockup when expanded and standalone symbol when collapsed. |
| Direct SVG render inspection | All four masters rendered with the symbol, full `CLASVIORA AI` spelling and exact tagline where applicable; explicit text fitting prevented fallback-font clipping. |

PNG lockups were intentionally not generated because Space Grotesk is unavailable and unverified locally. A verified font file or approved font-loading/licensing decision is required before PNG rasterization.
## Module 03 final completion review — 19 December 2026

This final review preserved the frozen Master Project Blueprint 2.1 and recorded the owner-authorized amendment: all interactive/simulated public demonstrations are removed and replaced by exactly two independent video-only sections.

### Corrections and verification

- Replaced the former `guest-demo.tsx` with `demo-video-section.tsx`; hero and demonstration sources are independently configured by `NEXT_PUBLIC_HERO_VIDEO_URL` and `NEXT_PUBLIC_DEMO_VIDEO_URL`. With both unset, each frame is pure black, contains no text or fake controls, and makes no media request. `Watch Demo` remains an anchor to `#demo`.
- Removed exclusively related `contact-form.tsx`, `lib/validation.ts`, `tests/validation.test.mjs`, and stale demo/Showcase CSS. Authenticated project/training logic was not removed.
- Confirmed `/about` and `/showcase` are not in the route manifest, sitemap, service-worker routes, navigation or footer; both return 404 in browser E2E. No `.showcase-*` selectors remain.
- Confirmed the four horizontal SVG masters, theme-aware header/sidebar/footer placement, collapsed standalone symbol, exact spelling/tagline, transparent root canvases, and all five architecture illustration mappings. PNG horizontal lockups remain blocked because Space Grotesk is not installed or supplied with a verified local license/font file.
- Confirmed header links, theme persistence, direct contact `mailto:`/`tel` links, black video sections, skip link, mobile menu, reduced motion, 320/375/390/768/1024/1440 overflow checks and current production routes.

### Exact commands and observed results

| Command | Result |
| --- | --- |
| `npx eslint . --no-color` from `apps/web` | Exit 0; no diagnostics. |
| `npx tsc --noEmit --pretty false` from `apps/web` | Exit 0. |
| `node --experimental-strip-types --test tests/auth.validation.test.mjs tests/recovery-cookie.test.mjs tests/dashboard.client.test.mjs` | Exit 0; 8 passed, 0 failed. Removed guest-demo validation tests were not rerun. |
| `node --test tests/browser.test.mjs` against the development server | Exit 0; 4 passed, 0 failed. |
| `npx next build` from `apps/web` | Exit 0; production build completed and route manifest contained no `/about` or `/showcase`. |
| `npx next start -p 3100` plus `E2E_BASE_URL=http://127.0.0.1:3100 node --test tests/browser.test.mjs` | Exit 0; 4 production-mode public browser smoke tests passed. Server was stopped afterward. |

The full `test:e2e` wrapper including authenticated browser tests was not executed because this review was limited to public Module 03 behavior; live authenticated verification remains a Module 04 dependency. No package installation, commit, push or deployment occurred.

### Outstanding requirements

Mandatory before launch: owner-supplied hero and demonstration video sources; approved/licensed Space Grotesk asset if PNG horizontal lockups are required; final legal review and the missing registered legal identity, entity type/registration number, registered address, governing-law jurisdiction/venue, privacy/data-protection and grievance contact, and final legal approval; production domain/HTTPS/deployment configuration; live authenticated and cross-user verification.

Optional: social preview image, dedicated hero/AI-assistance illustrations and notification-specific icon.

Intentionally deferred: real dataset collection, training/evaluation/inference, live email delivery, full chatbot backend, advanced VIORA functionality and deployment-specific SEO/security values. Module 04 was not started.

## Module 04 independent corrections and database verification — 20 December 2026

Scope: repaired the local API Python environment, performed read-only hosted database checks, and corrected the authentication browser tests. No hosted users, emails, migrations, roles, permissions, application auth flows, commits, pushes or deployments were changed.

### Python environment

The original `apps/api/.venv/pyvenv.cfg` referenced the unavailable WindowsApps Python 3.12.10 executable. No Python 3.11 interpreter or Python launcher registration was available. The project manifest permits Python `>=3.11,<3.13`; the existing compatible bundled Python 3.12.14 was used. The broken environment was preserved at `apps/api/.venv-broken-python31210`, and a new `apps/api/.venv` was created without changing dependency versions. Existing package files were reused locally from the preserved environment; no package download or installation occurred.

| Check | Result |
| --- | --- |
| New venv interpreter | Python 3.12.14; `pyvenv.cfg` points to the existing bundled interpreter. |
| Imports and locked versions | FastAPI 0.168.0, SQLAlchemy 2.0.59, psycopg 3.3.10, Alembic 1.20.1, pytest 9.2.0, HTTPX 0.29.0 and PyJWT 2.15.1 imported successfully. |
| Fresh API suite | `python -m pytest tests -q -p no:cacheprovider --basetemp <workspace temp>`: 46 passed, 7 skipped, 3 warnings. |
| Focused auth API tests | `python -m pytest tests/test_auth.py -q`: 5 passed. |

### Hosted database read-only verification

The runtime URL is separately configured with username `clasviora_runtime`, host `aws-1-eu-west-1.pooler.supabase.com`, port 5432 and database `postgres`. Its connection fails before authentication with the sanitized pooler error `ENOIDENTIFIER: no tenant identifier provided`, so restricted runtime identity, runtime grants and runtime `SET LOCAL ROLE` behavior remain unverified. This is a pooler username/tenant compatibility issue, not evidence that the restricted connection is secure.

The separate migration URL is configured with a different username and connected successfully as `current_user=postgres`, `session_user=postgres`. Read-only metadata showed: `clasviora_runtime` exists as LOGIN, NOSUPERUSER, NOBYPASSRLS; `image_automl_api` and `image_automl_api_write` exist as NOLOGIN, NOSUPERUSER, NOBYPASSRLS; the runtime role is a member of both application roles; 18 RLS-enabled tables out of 19 public tables; 66 policies across 18 tables; migration revision `20261218_0011`; and distinct runtime/migration configured values. The migration connection itself could not `SET LOCAL ROLE image_automl_api` or `image_automl_api_write` (`permission denied`), so effective scoped role switching is not verified. No database writes were executed.

### Authentication Playwright correction

Updated `apps/web/tests/auth.browser.test.mjs` to branch on the actual configured/unconfigured authentication state instead of requiring Supabase to be unconfigured. Assertions for configured controls, unconfigured fallback, registration validation, password visibility, responsive layout, protected dashboard redirects and rejection of external callback destinations remain active. The corrected test command was `$env:E2E_BASE_URL='http://127.0.0.1:3000'; node --test tests/auth.browser.test.mjs`: 3 passed, 0 failed. No hosted registration, login, OAuth, recovery or email operation was submitted.

### Changed files and owner actions

Changed: `apps/web/tests/auth.browser.test.mjs` and this record. Local ignored environment paths were repaired/preserved as described above. Owner action required: provide the corrected Supabase pooler runtime username/tenant-compatible connection credential, then authorize a repeat of the same read-only runtime identity, role-switch, grant and RLS checks. Do not treat the current migration connection as a runtime security verification.

## Module 04 runtime database connection correction — 20 December 2026

Scope: corrected only the ignored local runtime pooler username and performed fresh read-only runtime, migration-separation, role-switch, RLS and API checks. No hosted roles, grants, passwords, migrations, data, users, emails, commits or deployments were changed.

### Runtime username correction

The Supabase project reference derived from the configured project URL and the migration pooler username was `jogcujhagdmahutqfpyi`; both references agreed. The ignored `apps/api/.env` runtime username was changed from `clasviora_runtime` to `clasviora_runtime.jogcujhagdmahutqfpyi`. The runtime password, pooler host, port, database, connection parameters and `MIGRATION_DATABASE_URL` were preserved. No full URL or secret was printed. The repaired local environment remains Python 3.12.14; the project constraint remains `>=3.11,<3.13`, while the frozen blueprint's preferred version is Python 3.11. No interpreter or dependency version was changed.

### Fresh runtime verification

| Check | Result |
| --- | --- |
| `SELECT 1` | Passed. |
| Identity | `current_user=clasviora_runtime`, `session_user=clasviora_runtime`. |
| Runtime attributes | `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION`, `INHERIT`. |
| Runtime memberships | Member of `image_automl_api` and `image_automl_api_write`; both inherit. |
| Effective access | 18 public application tables selectable through inherited application-role grants; no direct runtime table grants. |
| RLS | 18 of 19 public tables have RLS enabled. The only exception is `alembic_version`. |

### Application role switching

`SET LOCAL ROLE image_automl_api` and `SET LOCAL ROLE image_automl_api_write` both fail with the sanitized error `permission denied to set role`. Read-only predicates show membership and inheritance are present, but `pg_auth_members.set_option=false` for both memberships. The minimum correction is to grant the SET membership option for these two existing roles to `clasviora_runtime`; this requires explicit owner/database-admin approval and was not executed. The runtime connection must not be considered fully verified for the application's current transaction-scoped role-switch implementation until that correction is approved and retested.

### RLS discrepancy assessment

The table without RLS is `public.alembic_version`, the standard Alembic migration bookkeeping table. It does not store user or application records, is not referenced by the public API, and has no grants to `clasviora_runtime`, `image_automl_api` or `image_automl_api_write`. Enabling RLS is not necessary for this bookkeeping table under the current access model; the application-data tables remain RLS-enabled. This conclusion is based on catalog/source inspection and read-only metadata, not a migration.

### Separation and API checks

The runtime connection uses `clasviora_runtime.jogcujhagdmahutqfpyi`; the separate migration connection uses its authorized `postgres.<project-ref>` identity. Their configured values are distinct, and the API loader reads `DATABASE_URL` for runtime access rather than falling back to `MIGRATION_DATABASE_URL`. `.env` remains Git-ignored. A local API instance on port 8001 returned HTTP 200 for `/health`, HTTP 401 for `/api/v1/profile`, and HTTP 401 for `/api/v1/projects`; it was stopped after verification.

Fresh existing security/API tests remain: 46 passed, 7 skipped, 3 warnings; focused auth tests 5 passed. No hosted application data or authentication operation was performed.

## Module 04 email verification callback diagnosis and correction — 19 December 2026

### Root cause

The live confirmation email and Supabase acceptance were successful. Source inspection identified the user-experience defect in `apps/web/src/app/auth/callback/route.ts`: after exchanging the confirmation code/token hash and confirming `email_confirmed_at`, the route immediately redirected to `/login?state=verified`. The verification page only rendered an invalid-link state and had no success state. The callback also returned before applying pending cookies, consistent with the existing safety decision not to silently sign a cross-browser confirmation link into the recipient's account. Repeated or consumed links continued to use the invalid-link redirect. No evidence indicated a Resend delivery failure, duplicate application request, or token consumption by the application; the observed failure was the callback/UI state design.

### Correction

- Added `verification-cookie.ts`, a signed, user-bound, ten-minute HttpOnly marker using the existing server-only recovery signing secret.
- Successful email callbacks now redirect to `/verify-email?state=verified&next=...` only after Supabase verification succeeds and set the signed marker.
- Existing authenticated sessions may continue to a validated internal destination; cross-browser confirmation links do not silently establish a new session and offer Continue to Login instead.
- The Verify Email page validates the signed marker server-side and, when applicable, matches it to the authenticated user before offering Dashboard continuation. A URL-only `state=verified` value cannot produce the success screen.
- Invalid, expired, consumed and duplicate callback requests retain the invalid-link path. Safe internal redirect validation remains enforced.
- Added a VIORA `Email verified` success event. Existing error mutation handling and resend cooldown/generic eligibility feedback remain intact.

### Fresh verification

| Check | Result |
| --- | --- |
| Frontend unit/contract tests | 10 passed, 0 failed, including signed verification-marker validity and fail-closed tests. |
| ESLint | Passed. |
| TypeScript | Passed. |
| Production build | Passed. |
| Existing authentication Playwright tests | 3 passed, 0 failed. |
| Local signed-marker browser smoke | Valid marker without a session showed success and Continue to Login; unsigned `state=verified` showed no success and remained on Verify Email. |
| Live end-to-end confirmation | Not rerun; no additional email or hosted confirmation attempt was authorized. |

The previous live result remains evidence that SMTP, email receipt and Supabase confirmation worked. A fresh authorized confirmation-link test is still required to verify the complete corrected hosted path, including the actual template URL, token exchange and browser cookie behavior. No Supabase or Resend settings were changed.

### Manual final verification

1. Use the already received confirmation email or request one only with owner approval.
2. Open the link once in the intended browser.
3. Confirm `Email verified successfully!` appears.
4. If that browser already had the authenticated session, confirm Continue to Dashboard stays on the validated internal dashboard path; otherwise confirm Continue to Login appears and no account is opened automatically.
5. Open the same link again and confirm the invalid/consumed-link state appears without a session or dashboard access.

Updated authentication documentation: `README.md` and `docs/auth_contract.md`. Modified implementation/test files: `apps/web/src/app/auth/callback/route.ts`, `apps/web/src/app/verify-email/page.tsx`, `apps/web/src/components/auth/verify-panel.tsx`, `apps/web/src/lib/auth/verification-cookie.ts`, `apps/web/tests/verification-cookie.test.mjs`, `apps/web/tests/auth.browser.test.mjs`, `apps/web/package.json`, and this record.

## Module 04 controlled SMTP resend verification — 19 December 2026 UTC

Scope: one owner-authorized verification-email resend to the previously recorded unconfirmed test account. No registration, password reset, account deletion, SMTP configuration change, API-key change, repeated attempt, commit, push or deployment was performed.

- The existing local Next.js application was already running at `http://127.0.0.1:3000`; `/register` returned HTTP 200 with the registration form.
- Read-only Supabase Auth settings returned HTTP 200: signup enabled, email enabled, confirmation required, and Google enabled.
- Source inspection confirmed registration uses `auth.auth.signUp` with an internal `/auth/callback?type=email&next=/dashboard` redirect, while verification resend uses `auth.auth.resend({ type: "signup", email, options: { emailRedirectTo } })`.
- The recorded owner-authorized recipient was `dwivedichanchal1@gmail.com`. Historical controlled signup evidence showed the account existed but remained unconfirmed, so resend was selected; no fresh registration was attempted.
- Exactly one actual application resend request was made at `2026-12-19T01:24:49.327Z` UTC. Sanitized request details: `POST /auth/v1/resend`, type `signup`, recipient domain `gmail.com` with the address masked.
- Supabase response: HTTP 200, accepted, no returned error/error code/message. The UI displayed the neutral eligibility message: `If this address is eligible, a new link may arrive. Please wait at least a minute before retrying.`
- This proves the application requested delivery and Supabase accepted the resend. It does not prove SMTP handoff, Resend acceptance, inbox delivery, spam placement, or link usability.

Required owner confirmation: inspect Supabase Auth Logs and Resend Email Activity for the recorded UTC timestamp and recipient, then confirm whether Resend accepted the message and whether it arrived in inbox/spam. No further resend should be attempted during this verification.

## Module 04 restricted database role correction attempt — 20 December 2026

Scope: read-only pre-change inspection and the owner-authorized attempt to enable `SET TRUE` on the two existing `clasviora_runtime` memberships. No alternative credentials, privilege escalation, role changes, grants, migrations, data changes, users, emails, commits or deployments were used.

### Pre-change state

PostgreSQL server version is `17.12`. The migration connection identity was non-superuser `postgres` with `CREATEROLE` enabled. Existing memberships were:

| Member | Granted role | Grantor | ADMIN | INHERIT | SET |
| --- | --- | --- | --- | --- | --- |
| `clasviora_runtime` | `image_automl_api` | `postgres` | false | true | false |
| `clasviora_runtime` | `image_automl_api_write` | `postgres` | false | true | false |

The target roles remain `NOLOGIN`, `NOSUPERUSER` and `NOBYPASSRLS`; the runtime role remains `LOGIN`, `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE` and `NOREPLICATION`.

### Authorized correction result

The exact authorized command was attempted for `image_automl_api`:

`GRANT image_automl_api TO clasviora_runtime WITH SET TRUE`

PostgreSQL rejected it before any change:

`permission denied to grant role "image_automl_api"`

`Only roles with the ADMIN option on role "image_automl_api" may grant this role.`

The second authorized grant was not attempted after the first failed. No membership option changed. The minimum owner action is to provide an explicitly authorized role-admin/database-admin execution of both exact `WITH SET TRUE` grants, without ADMIN OPTION, additional privileges, role creation, or permission escalation. The current migration identity cannot perform this correction.

### Verification status after the blocked attempt

Successful scoped role-switch, pool-isolation, and post-correction privilege checks were not claimed because the correction was not applied. The previously verified runtime identity and RLS findings remain unchanged: runtime connects as `clasviora_runtime`, `alembic_version` is the only non-RLS public table and has no runtime/application grants, and application-data RLS remains enabled on 18 tables. Fresh regression tests were not rerun after the blocked database change because no database state changed; the prior recorded API and Playwright results remain historical evidence.

## Module 04 post-correction database security verification — 20 December 2026

Scope: independently verified the owner-applied `SET TRUE` membership correction using the existing runtime and migration connections. No additional permissions, roles, passwords, migrations, hosted users, application data, emails, commits or deployments were changed.

### Saved membership and runtime switching

Both memberships now independently verify as `ADMIN=false`, `INHERIT=true`, `SET=true`, with grantor `postgres`:

| Member | Granted role | Result |
| --- | --- | --- |
| `clasviora_runtime` | `image_automl_api` | Corrected and verified. |
| `clasviora_runtime` | `image_automl_api_write` | Corrected and verified. |

The restricted runtime connection passed `SELECT 1` and connected as `current_user=clasviora_runtime`, `session_user=clasviora_runtime`. Within rolled-back transactions, `SET LOCAL ROLE image_automl_api` and `SET LOCAL ROLE image_automl_api_write` both succeeded; each showed the requested role as `current_user` while preserving `session_user=clasviora_runtime`. Rollback restored the runtime identity after each scope. A subsequent pooled connection also returned the runtime identity, with no role leakage. `SET LOCAL ROLE postgres` was rejected with `permission denied to set role "postgres"`.

### Least privilege and inherited permissions

The runtime remains `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, `NOREPLICATION` and `INHERIT`. Application roles remain `NOLOGIN`, `NOSUPERUSER` and `NOBYPASSRLS`. Runtime and migration credentials remain separate, and `.env` remains excluded from Git.

Effective table privilege counts across the 18 application tables were: runtime `SELECT=18, INSERT=10, UPDATE=0, DELETE=1`; read role `SELECT=18, INSERT=0, UPDATE=0, DELETE=0`; write role `SELECT=16, INSERT=10, UPDATE=0, DELETE=1` (updates are column-scoped grants). The runtime's `INHERIT=true` therefore provides inherited write capabilities before an explicit role switch. The API's transaction helper immediately scopes every connection to the read or write role, so application-level separation is meaningful, but a defense-in-depth hardening option would be `NOINHERIT` for the runtime login. That is an additional permission change and was not performed.

### RLS and hosted checks

Fresh hosted metadata verified 18 RLS-enabled application tables, 66 policies across 18 tables, migration revision `20261218_0011`, and zero PUBLIC table grants. `public.alembic_version` remained inaccessible to runtime, read and write roles. With no `app.verified_user_id` context, both scoped roles returned zero rows for `profiles` and `projects`; no protected records were exposed. Owner-scoped two-user isolation was not claimed because no hosted test users were created. Isolated two-user PostgreSQL tests remain gated by the disposable `TEST_DATABASE_URL` prerequisite.

### Fresh regression tests and skipped tests

`python -m pytest tests -q -rs -p no:cacheprovider --basetemp <workspace temp>`: 46 passed, 7 skipped, 3 warnings. The seven skips are:

- `test_dashboard_postgres.py:30` and `:70` (2): require `TEST_DATABASE_URL` for disposable Postgres integration; not executable against hosted data under this task.
- `test_lifecycle.py:82` (1): requires `TEST_DATABASE_URL` for a disposable migrated database; not executable without that isolated prerequisite.
- `test_profile_postgres.py:21` (2): require `TEST_DATABASE_URL` for disposable Postgres integration; not executable without the isolated database.
- `test_wizard_postgres.py:80` (1): requires `TEST_DATABASE_URL` for a disposable migrated database; not executable without that isolated prerequisite.

The skips do not block local authentication baseline completion, but controlled two-user/RLS integration remains a Module 04 launch dependency. Fresh authentication Playwright tests passed 3/3. Fresh API checks returned `/health` 200, `/api/v1/profile` 401, and `/api/v1/projects` 401.

## Module 06 Gemini configuration and connectivity verification — 21 December 2026

The ignored `apps/api/.env` was inspected without printing secret values. `GEMINI_API_KEY` is present and non-empty, `GEMINI_FREE_TIER_CONFIRMED=true`, and the file is excluded by `.gitignore`. `GEMINI_MODEL` was absent and was set to `gemini-3.5-flash-lite` after checking current official Google documentation. Safe placeholders for all three variables were added to `apps/api/.env.example`.

Google's official model page identifies `gemini-3.5-flash-lite` as stable, fast and cost-effective, with multimodal inputs, structured-output support and free-of-charge input/output on the Free Tier. The structured-output documentation confirms JSON Schema support. No paid fallback or billing activation was used.

The existing adapter initially rejected the configured key because its safe-character regex excluded the provider's valid period character. The allowlist was corrected to accept periods while continuing to reject header-unsafe characters. The key remains backend-only; repository search found no frontend use, logging or API response exposure.

Exactly one live, no-retry Gemini request was made using the existing adapter payload boundary and a synthetic Cat/Dog example. Result: HTTP 200, model `gemini-3.5-flash-lite`, duration 2.834 seconds, `finishReason=STOP`, server-side `AnalysisResult` validation passed with 2 classes and 2 recommendations. Provider usage metadata reported 214 prompt tokens, 482 candidate tokens and 696 total tokens. The response was not persisted to Supabase or any project record.

Fresh focused regression command:

`apps/api/.venv/Scripts/python.exe -m pytest -q tests/test_ai_analysis.py tests/test_wizard_schemas.py tests/test_ml_registry.py` — exit 0, 17 passed, 1 existing pytest cache-permission warning. No additional live provider request was made.

## Module 06 intelligent project creation wizard — 21 December 2026

Implemented the existing `/dashboard/projects/new` placeholder as a four-step authenticated wizard: Define Your Project, Intelligent Analysis, Choose Architectures, and Review & Start Processing. Drafts are created and updated server-side with revision checks; the draft ID is retained only as a non-sensitive session recovery pointer and URL query parameter. Refresh recovery reloads the owner-scoped draft, classes, analysis and architecture selections. No browser cache stores class content or provider output.

The final validation contract is 3–80 characters for project names, 2–5 classes, existing 2–100 character class-name constraints, and 20–500 characters for class descriptions. Inputs are normalized, class names are case-insensitive unique, and the API remains authoritative. Frontend architecture IDs map explicitly to the canonical database/API values: `resnet50` → `ResNet50`, `efficientnet_v2_s` → `EfficientNetV2-S`, `mobilenet_v3_large` → `MobileNetV3-Large`, `convnext_tiny` → `ConvNeXt-Tiny`, and `vit_b_16` → `ViT-B/16`.

Analysis uses the existing Gemini endpoint, fingerprint cache, input-version binding, per-user/project cooldown, bounded adapter retries and safe provider errors. The UI separates blocking issues from advisory warnings, requires explicit confirmation, invalidates stale analysis after class/name edits, and renders provider text as text only. Target policy is deterministic: `simple` 100–150 images/class, `moderate` 150–250, and `visually_similar` 250–500; targets are estimates and no images are collected in this module.

Architecture selection uses the five approved registry entries, preserves Gemini recommendation explanations without restricting user choice, and persists canonical selections with the draft revision. Review shows the current classes, confirmed analysis summary, estimates and selected architectures. Submission uses the existing idempotency-key processing contract; the backend rechecks ownership, draft eligibility, current fingerprint/input version, confirmed non-blocking analysis and at least one architecture before admission. The worker remains unavailable until Module 07 is configured, so the UI reports that state truthfully and preserves the draft without creating a fake job.

Focused checks after implementation:

- `npm run typecheck --workspace apps/web --script-shell=powershell`: passed.
- `npm run lint --workspace apps/web --script-shell=powershell`: passed after removing unused imports/state; no warning remains in the wizard files.
- `npm run test --workspace apps/web --script-shell=powershell`: 14 passed, including the new wizard normalization, duplicate detection and architecture mapping tests.
- `npm run build --workspace apps/web --script-shell=powershell`: passed; `/dashboard/projects/new` compiled as a dynamic route.
- `apps/api/.venv/Scripts/python.exe -m pytest -q apps/api/tests/test_wizard_schemas.py apps/api/tests/test_ai_analysis.py`: 15 passed, 1 existing pytest cache-permission warning.

No additional live Gemini request, hosted mutation, package installation, worker implementation, image collection or training was performed. Responsive CSS covers 320–1440px layouts, keyboard-native buttons/inputs/checkboxes, visible focus styles from the dashboard system, and reduced-motion behavior. Browser E2E and hosted authenticated wizard execution remain deferred until owner-provided authenticated browser infrastructure and the Module 07 worker are available.

## Module 05 dashboard completion and corrections — 21 December 2026

The dashboard foundation was corrected without implementing the Module 06 project wizard or later ML/worker modules. Rename now uses the dedicated `PATCH /api/v1/projects/{id}/rename` contract with `name` and `expected_revision`. Deletion now sends the required `expected_revision` query parameter and exact `X-Confirm-Project-Name` header. Successful mutations invalidate the project, project-list and summary queries; stale revisions, ownership failures and active-job protections remain server-enforced. The pending project-creation page remains unchanged and truthful.

Model-detail tabs now expose valid tab/list/tab-panel relationships, selected and focus state, arrow-key navigation, Home/End navigation and visible focus. The project deletion alert dialog now has labelled description, initial focus, Tab trapping, safe Escape cancellation and focus restoration. Existing reduced-motion, mobile drawer, theme and VIORA event behavior were preserved.

Fresh checks:

- `npm run test --script-shell=powershell`: exit 0, 11 frontend tests passed, including lifecycle endpoint/header regression coverage.
- `npm run lint --script-shell=powershell`: exit 0, no warnings or errors.
- `npm run typecheck --script-shell=powershell`: exit 0.
- `npm run build --script-shell=powershell`: exit 0, production build completed.
- `apps/api/.venv/Scripts/python.exe -m pytest -q tests/test_lifecycle.py tests/test_dashboard_contract.py tests/test_profile.py tests/test_auth.py`: 13 passed, 1 disposable-Postgres test skipped because `TEST_DATABASE_URL` was not set, with two existing warnings.
- `npm run test:e2e --script-shell=powershell`: exit 0, 7 production-browser tests passed. These verify public/auth routes, protected-dashboard redirect, safe callback redirect, mobile overflow, keyboard focus and reduced motion; no hosted authenticated dashboard session was created.

Historical disposable-Postgres dashboard, profile and lifecycle checks remain evidence for local RLS/ownership behavior. Hosted two-user isolation, real project deletion, storage cleanup, worker processing, exports, reports, external notifications and authenticated dashboard browser flows remain unverified or deferred. The current approved theme UI remains Light/Dark; legacy or server `system` values normalize to Light.

Modified for this correction: `apps/web/src/lib/dashboard/client-api.ts`, `apps/web/src/app/dashboard/api/[...path]/route.ts`, `apps/web/src/components/dashboard/lifecycle-actions.tsx`, `apps/web/src/components/dashboard/model-detail/model-detail-panel.tsx`, `apps/web/src/app/dashboard/dashboard.css`, `apps/web/src/app/dashboard/projects/[id]/page.tsx`, `apps/web/src/lib/dashboard/types.ts`, `apps/web/tests/dashboard.client.test.mjs`, `apps/api/tests/test_lifecycle.py`, `README.md`, and this record.

### Provisioning documentation and remaining blockers

Provisioning instructions were updated in `README.md`, `docs/auth_contract.md`, and `apps/api/.env.example` to require both existing `WITH SET TRUE` grants without `ADMIN OPTION`. No migration is required for this membership-only correction. Remaining blockers are controlled two-user hosted isolation, live email/SMTP verification, and the broader owner-approved authentication launch checks. Database security approval is recommended for the corrected role-switch baseline, with the `NOINHERIT` hardening option and two-user isolation tracked separately.

## Module 07A approved dataset and ML dependencies — 21 December 2026

The verified Docker Desktop/WSL 2 infrastructure uses the relocated Docker data directory `D:\DockerData\DockerDesktopWSL`, 4 GB WSL memory, 4 processors and 2 GB swap. The existing project environment remains Python 3.12.14 with CPU-only `torch==2.9.1`, `torchvision==0.24.1` and `numpy==2.5.5`. No Docker image, container, hosted resource or model weight was used.

Before installation, `apps/api/.venv/Scripts/python.exe -m pip freeze` was captured at `D:\DockerData\clasviora-module07a-before-freeze.txt`. The configured package source was the default PyPI index used by pip; official PyPI metadata verified the selected projects and Python 3.12 classifiers where published. The pinned resolver dry run preserved Torch, Torchvision and NumPy and proposed no core-package replacement. PyPI package references: [opencv-python-headless](https://pypi.org/project/opencv-python-headless/), [ImageHash](https://pypi.org/project/ImageHash/), [pandas](https://pypi.org/project/pandas/), [open_clip_torch](https://pypi.org/project/open-clip-torch/), and [scikit-learn](https://pypi.org/project/scikit-learn/).

Owner-approved installation command, executed only in `apps/api/.venv` with the pip cache on D:, completed successfully:

`python -m pip install --upgrade-strategy only-if-needed opencv-python-headless==5.1.0.95 ImageHash==5.0.3 pandas==3.1.2 open_clip_torch==4.3.0 scikit-learn==1.10.0`

Installed direct dependencies: `opencv-python-headless==5.1.0.95`, `ImageHash==5.0.3`, `pandas==3.1.2`, `open_clip_torch==4.3.0`, and `scikit-learn==1.10.0`. Necessary transitive packages included `scipy==1.18.1`, `PyWavelets==1.10.0`, `timm==1.0.32`, `huggingface-hub==2.8.0`, `safetensors==0.8.0`, `tiktoken==0.14.0`, `PyYAML==6.0.5`, `joblib==1.6.0`, `threadpoolctl==3.8.0`, `narwhals==2.31.0`, `regex==2026.12.19`, `ftfy==6.3.1`, `httpx2==2.18.1`, `httpcore2==2.18.1`, `hf-xet==1.8.2`, `truststore==0.10.5`, `requests==2.34.2`, `urllib3==2.8.1`, `cloudpickle==3.1.3`, `tqdm==4.70.2`, and related already-satisfied dependencies. No CUDA package was installed and no duplicate OpenCV distribution was present.

`pip check` passed. Synthetic smoke tests passed for OpenCV image conversion, Pillow/OpenCV interoperability, ImageHash perceptual hashing, Pandas statistics, scikit-learn splitting/accuracy, OpenCLIP `ViT-B-32` configuration discovery, FastAPI, Celery and Redis imports. Torch remained `2.9.1+cpu`, Torchvision remained `0.24.1+cpu`, NumPy remained `2.5.5`, and CUDA remained unavailable. OpenCLIP was imported without initializing a model or downloading pretrained weights. The D: pip cache contains approximately 0.12 GB; the installed footprint of the five direct packages and their newly installed transitive packages is approximately 428.1 MB by package RECORD-file summation.

The dependency declarations were updated in `apps/api/pyproject.toml` under the existing `ml` optional extra. Linux worker installation remains to be verified separately; Windows wheel success does not establish Linux container compatibility. Dataset/provider requests, model weights, training, Valkey and worker execution remain intentionally deferred.

## Module 07A local Valkey and disposable PostgreSQL — 21 December 2026

Added `infra/docker-compose.local.yml` for the bounded local service stack. The exact pulled image references were `valkey/valkey:8.1.13-alpine` (`linux/amd64`, digest `sha256:bed06242130285d540e3ab29a3a4128b72a05aeef0753d89320d5c1bd9a3998f`, local image size 61,774,154 bytes) and `postgres:17.12-alpine3.25` (`linux/amd64`, digest `sha256:84962f84a57fd2e6333de040999ad81cb6497e10bbf428579955fec06c5db325`, local image size 438,708,164 bytes). Both are official upstream images; no ML image was pulled. Docker data remains on the D: Docker Desktop store.

The Compose file binds Valkey to `127.0.0.1:6380` because the preferred host port 6379 was occupied by an existing native `redis-server` process. PostgreSQL binds to `127.0.0.1:5433`. Valkey has a 256 MB container limit, 192 MB internal maxmemory, `noeviction`, AOF persistence and a health check. PostgreSQL has a 512 MB container limit and a health check. Both use `restart: no` and named Docker-managed volumes. Local credentials were generated into ignored `infra/local/.env.local`; only local service URLs were added to ignored `apps/api/.env`. No secret values were recorded here.

At the resource check, Valkey used approximately 3.6 MiB of its 256 MiB limit and PostgreSQL approximately 48.4 MiB of its 512 MiB limit. Host capacity was approximately 35.38 GB free on C: and 258.58 GB free on D:.

Compose validation passed. Both containers reached healthy status. Authenticated Valkey `PING` passed; an unauthenticated Valkey request was rejected. Python Redis connectivity passed. Celery broker connection and Redis result-backend read passed without submitting a task. PostgreSQL authenticated connectivity passed against database `clasviora_test`, server major version 17, and the explicit destination was verified as loopback before migrations. No hosted database was contacted or mutated.

The existing bootstrap and Alembic migration reached revision `20261218_0011`. The existing `postgres_rls.sql` fixture reported `RLS PASS`; `test_profile_postgres.py` passed 2/2. The existing `postgres_projects_rls.sql` fixture reported its project RLS pass, but `test_dashboard_postgres.py` reported 1 passed and 2 failed because `dashboard_summary` currently returns `revision` and `input_version` fields rejected by `DashboardSummaryResponse`. This is an existing application/schema contract issue, not a service connectivity failure.

On a clean disposable reset, `test_wizard_postgres.py` and `test_lifecycle.py` passed 5/5. The existing `postgres_wizard_rls.sql` fixture separately reported `status transition unexpectedly allowed`; that security-fixture assertion remains unresolved and was not weakened. The focused non-hosted regression command covering auth, profile, data security, AI analysis, wizard schemas and ML registry passed 29 tests with one existing pytest cache-permission warning. No processing task, provider request, image collection or model training was performed. No Valkey or PostgreSQL container is running after verification; both named volumes were preserved.

Remaining local limitations are the dashboard response-model mismatch, the wizard RLS fixture status-transition failure, unavailable disposable-Postgres test idempotence after cluster-role reuse, and unverified Linux worker-container compatibility. Hosted Supabase isolation remains distinct from these local checks.

## Module 07A database integration and security regression correction — 21 December 2026

Source inspection identified two regressions. Project list/summary queries selected `revision` and `input_version`, while their public response models intentionally forbid those lifecycle fields; project detail legitimately retains them. The wizard status policy admitted writes without a database transition guard, so an API writer could attempt an arbitrary status unless the application path prevented it. The existing SQL fixture also expected the legitimate `draft -> queued` admission to fail, which conflicted with the approved processing contract.

Implemented the smallest scoped correction: `project_data.py` now uses a list/summary projection without lifecycle fields and a detail projection with them; migration `20261218_0012_status_transition_guard.py` adds the forward status-transition trigger, narrows API admission to `draft|failed|cancelled -> queued`, and adds the restricted `image_automl_worker` policies required for the approved worker transitions. `processing.py` locks only the job row in joined transition queries. Lifecycle rename/deletion reads no longer use an UPDATE lock that can disappear under the queued-row policy; their writes remain revision-guarded. The wizard SQL fixture now proves API invalid-transition denial, valid API admission, worker transitions, worker invalid-transition denial and cross-owner isolation. The lifecycle fixture uses the worker role for its simulated processing completion rather than bypassing the new guard.

Verification after the correction:

| Command or check | Result |
|---|---|
| `apps/api/.venv/Scripts/python.exe -m py_compile ...` for changed Python/migration/test files | Exit 0 |
| Focused dashboard, wizard schema, lifecycle and disposable wizard tests | `10 passed, 2 skipped, 1 existing pytest cache-permission warning` |
| `test_wizard_postgres.py` plus `test_lifecycle.py` with the disposable local database | `5 passed, 1 existing pytest cache-permission warning` |
| `postgres_wizard_rls.sql` on the disposable local database | Exit 0: `WIZARD RLS PASS: ownership, API admission, worker transitions, invalid transition denial, class isolation` |
| Focused auth/profile/data-security/AI-analysis/wizard-schema/ML-registry/dashboard/lifecycle regression suite | `36 passed, 1 skipped, 1 existing pytest cache-permission warning` |

These are local disposable-database and source-level results; no hosted Supabase database, user account, provider, worker task, model training or deployment was used. The migration is not applied to hosted Supabase. The warning is a local Windows permission warning for the existing `apps/api/.pytest_cache` directory and did not fail a test. Final loopback checks found no listeners on the disposable PostgreSQL port `5433` or Valkey port `6380`; no local service remained active.
## Module 07A worker infrastructure and ML runtime readiness — 19 December 2026

Added infra/worker.Dockerfile, infra/worker-requirements.txt, the profile-gated worker service in infra/docker-compose.local.yml, private storage helpers in apps/api/app/core/storage.py, and the harmless image_automl.worker_diagnostic task. Added apps/api/tests/test_storage.py and safe environment/documentation entries. The worker uses official python:3.12.14-slim-bookworm, installs Torch/Torchvision from the CPU-only PyTorch index, runs as UID/GID 10001, uses Celery concurrency 1, a 2.00 CPU limit, a 1.5 GiB memory limit, and has no published ports. The bind-mounted local storage root is on D: and is excluded from Git.

Measured local results:

| Check | Result |
|---|---|
| Worker image build | Passed. clasviora-worker:local built successfully; final image size was approximately 2.30 GB. Docker build used approximately 184 MB CPU Torch plus approved binary wheels; no CUDA package was installed. |
| Container identity and imports | Passed: UID 10001; torch==2.9.1+cpu; torchvision==0.24.1+cpu; celery==5.6.0; redis==7.1.0; open_clip_torch==4.3.0. torch.cuda.is_available() was False. |
| Compose runtime limits | Passed: 2,000,000,000 NanoCPUs and 1,610,612,736 bytes (1.5 GiB) memory. No published worker ports. |
| Worker startup and broker | Passed: Celery ready, authenticated Valkey connection established, inspect ping returned pong. |
| Harmless diagnostic task | Passed: image_automl.worker_diagnostic returned status=ok, confirmed CPU-only Torch and private storage, and removed its temporary probe. No processing task was submitted. |
| Local database identity | Passed read-only connectivity to disposable PostgreSQL; current identity was clasviora_test in clasviora_test, not a migration identity. Hosted database was not contacted. |
| Storage contract | Passed: private D: layout created for tmp, datasets, manifests, models/openclip and artifacts; UUID-scoped project/job paths and traversal rejection tests passed (2 passed, one existing pytest cache-permission warning). |
| Package integrity | Passed: container pip check reported no broken requirements. |

The proposed first OpenCLIP checkpoint is laion/CLIP-ViT-B-32-laion2B-s34B-b79K, loaded through OpenCLIP ViT-B-32/Hugging Face hub. The official OpenCLIP documentation identifies that model family and the Hugging Face model card identifies MIT licensing, a 224x224 ViT-B/32 model, and its research/out-of-scope deployment limitations. A metadata-only HEAD request measured open_clip_pytorch_model.bin at 605,219,813 bytes and returned the source ETag "ad1203a17ef4d53b418cec05d433c59f2be4d0f25c985da5b66bb64d01ee0a1e". No weights were downloaded. Owner approval is required before downloading this checkpoint to models/openclip and running the requested batch-size-4 CPU benchmark.

Hosted migration status remains intentionally unverified and unapplied. The exact procedure is: confirm the hosted target and backup, verify the migration role has transactional DDL/policy/trigger/role privileges, run alembic upgrade head against the explicitly approved hosted migration URL, verify alembic_version=20261218_0012, inspect the trigger/policies/worker role, run the hosted two-user isolation checks, and retain the downgrade migration as the recovery procedure. The migration takes normal table/role/policy DDL locks and should be applied during a low-traffic window; no hosted user records are changed. Explicit owner approval is required before any hosted connection or migration.

Local worker containers were stopped after verification with Compose; named local Valkey/PostgreSQL volumes were preserved. The worker is locally ready for controlled development diagnostics, but production worker authorization, hosted role compatibility, real dataset downloads, OpenCLIP relevance calibration, and model training remain unverified or deferred.
## Module 07 real collection preparation and OpenCLIP runtime — 19 December 2026

The owner approved exactly one OpenCLIP checkpoint for local development: laion/CLIP-ViT-B-32-laion2B-s34B-b79K, architecture ViT-B-32. The official OpenCLIP registry points to the LAION Hugging Face repository; the model card identifies MIT licensing but limits the model to research-oriented use and warns that deployed or unconstrained use is out of scope without thorough in-domain testing. Only the safe-tensor file open_clip_model.safetensors was downloaded to the ignored private D: storage path .local/clasviora-storage/models/openclip. Its measured size is 605,143,316 bytes and its SHA-256 is AC4F8C4B88AF6D963118CBF40AD93176D092ABBEDFCB752601AE1866352656E6, matching the published source ETag. No other checkpoint or training weight was downloaded.

Synthetic CPU benchmark results with torch==2.9.1+cpu, four Torch threads and no CUDA:

| Measurement | Result |
|---|---|
| Model initialization | 1.737 seconds |
| Peak working set | 1,545,719,808 bytes (approximately 1.44 GiB) |
| Batch 1 | 0.2099 seconds; output [1, 2]; finite |
| Batch 2 | 0.3258 seconds; output [2, 2]; finite |
| Batch 4 | 0.4894 seconds; output [4, 2]; finite |
| CPU utilization estimate | 14.9%, 15.6% and 33.5% of four threads for batches 1, 2 and 4 |

The measured peak remained below the current 1.5 GiB worker limit, but headroom is narrow. The limit was not increased. This is a local synthetic benchmark only and does not approve production use of the model.

Implemented provider and retrieval preparation without live collection. Wikimedia Commons and Openverse adapters use bounded class queries, capped pagination, transient retry handling and normalized source identifiers, URLs, creators, license names/versions/URLs, attribution and raw provider metadata snapshots. Automated collection accepts CC0/public-domain material only; CC BY remains review-gated and is not collected automatically. Secure retrieval validates HTTPS URLs, rejects credentials/explicit ports/private or special-use addresses, rechecks DNS per hop, validates redirects, limits response bytes and pixels, verifies image signatures and Pillow decoding, hashes content, writes only UUID-scoped private storage, persists manifests and removes failed temporary files. No provider request was made.

The disposable worker authorization fixture passed: WIZARD RLS PASS: ownership, API admission, worker transitions, invalid transition denial, worker least privilege, class isolation. The worker role was confirmed NOLOGIN, NOSUPERUSER, NOBYPASSRLS, NOCREATEDB and NOCREATEROLE, with bounded status/updated_at column privileges and event insertion only. No hosted credentials, hosted grants or hosted records were changed.

The focused regression suite covering auth, profile, data security, AI analysis, wizard schemas, ML registry, dashboard, lifecycle, storage and provider/retrieval behavior passed 44 tests with 1 existing pytest cache-permission warning. Provider tests used mocked responses and synthetic images. No real image-provider collection, project job, dataset download or model training was performed.

The first real Cat-vs-Dog demonstration remains approval-gated. Proposed bounded run: 10 eligible images per class, maximum 2 provider requests per class per provider, one page per request, 12 MiB per image, 25 million pixels per image, and private storage only. Owner approval is required before making live Wikimedia Commons or Openverse requests. Hosted migration 20261218_0012 also remains unapplied pending separate owner approval and hosted preflight confirmation.

## Module 07 reusable dataset pipeline integration — 21 December 2026

Implemented the bounded reusable dataset engine in `apps/api/app/data/pipeline.py`. It accepts project-scoped class names and descriptions, uses the approved Wikimedia Commons/Openverse adapters, persists one discovery/download budget across retries, rejects non-automatic licenses, validates image quality, performs exact/perceptual duplicate checks, applies OpenCLIP class relevance, balances accepted classes, creates group-aware train/validation/test assignments, writes only private UUID-scoped files and a private manifest, and reports shortfall rather than padding a dataset. The existing Cat/Dog demonstration was not rerun and no new live provider request was made.

Connected the existing durable processing contract to a Celery task in `apps/api/app/worker/celery_app.py`. Worker updates are transaction-scoped under `image_automl_worker`, job/project bindings are enforced by the existing RLS settings, each stage emits a durable event and metrics snapshot, cancellation is acknowledged by the worker, and terminal status is persisted only after the corresponding pipeline outcome. Added migration `20261218_0013_dataset_preparation.py` for private job metrics and manifest metadata plus a job-scoped worker read policy. The API SSE stream now sends current job snapshots rather than raw event rows, so reconnects and refreshes render authoritative status.

Updated `apps/web/src/components/dashboard/processing-panel.tsx` to show the eight approved dataset stages, persisted counters, class counts, split counts, terminal/error states, private-manifest confirmation and existing VIORA reactions. No fake progress, metrics or training claim was added. The task requires a dedicated `WORKER_DATABASE_URL`; it must not be a migration URL. The local worker cannot be declared end-to-end verified until migration 0013 is applied to the disposable database and a worker login authorized to assume `image_automl_worker` is provided.

Verification: Python bytecode compilation passed; pipeline/provider/retrieval/storage focused tests passed `10 passed` with the existing pytest cache-permission warning. The broader API regression suite passed `44 passed, 1 skipped` with the same warning. Web TypeScript checking, full ESLint and the production build passed. Existing browser smoke tests passed 6 of 7; one protected callback test failed because the local production server became unreachable with `ERR_CONNECTION_REFUSED`, so it is not counted as connected E2E. No disposable worker E2E, hosted migration, provider request, user-data mutation or training was performed in this pass. Module 07 development is ready for owner-approved disposable worker integration testing, not Module 08 training approval.

## Module 07 final connected integration testing — 21 December 2026

The owner-authorized disposable environment was started with the existing PostgreSQL, Valkey and worker resource limits. The migration target was verified as loopback `clasviora_test`; Alembic applied `20261218_0013`, then the required local corrections `20261218_0014` (write-only event sequence) and `20261218_0015` (queued cancellation transition). Final local revision: `20261218_0015 (head)`. No hosted Supabase connection or mutation occurred.

Provisioned local worker login checks passed: `NOSUPERUSER`, `NOBYPASSRLS`, `NOCREATEDB`, `NOCREATEROLE`, `NOINHERIT`; it can explicitly assume `image_automl_worker`. The worker can see one bound project/job, sees zero rows for a mismatched job/project binding, has no SELECT privilege on `processing_events`, and has INSERT privilege only. Processing and event tables both report RLS enabled.

Connected fixture success used the previously verified private Cat/Dog manifest, not provider requests. The real Celery task completed successfully: 20 accepted images (cat 10, dog 10), train/validation/test split `16/2/2`, 29 durable events, persisted metrics, private manifest, project/job `completed`, and all 20 manifest checksums matched. Cross-split duplicate groups were `0`; temporary files were `0` and empty temporary directories were removed. Resubmitting the completed task left the event count unchanged, confirming duplicate delivery protection.

The first connected attempt exposed and corrected two defects: event sequence calculation required an unauthorized event-table read, fixed by migration 0014; and Windows manifest separators were not normalized inside Linux, fixed in the fixture path reader. A controlled failure was persisted as `failed` with sanitized `dataset_preparation_failed` error details. A corrected cancellation run persisted both job and project as `cancelled` after the worker acknowledged `cancel_requested`.

Browser verification used a stable isolated production server with the test origin baked into the build. Existing browser smoke tests passed `7/7`, including protected callback safe-redirect behavior. The prior `ERR_CONNECTION_REFUSED` was caused by the build's `NEXT_PUBLIC_SITE_URL` remaining on port 3000 while the isolated server ran on port 3002; it was a test-environment origin mismatch, not an application defect. API regression and pipeline tests passed `46 passed, 1 skipped, 1 existing pytest cache-permission warning`. The single skipped test remains the previously documented infrastructure-dependent test. Web TypeScript, ESLint and production build passed.

Authenticated dashboard browser verification remains limited to existing public/auth smoke coverage because no local Supabase session was created for this task. Persisted processing state, counters, stage events and VIORA event dispatch were verified through source/API and the connected worker records; a real authenticated browser rendering check still requires an authorized local or hosted test session.

Hosted approval request: approve migrations `20261218_0012`, `20261218_0013`, `20261218_0014` and `20261218_0015` only after backup and target confirmation; provision a dedicated non-superuser, non-BYPASSRLS worker login with no createdb/createrole and only membership/SET capability for `image_automl_worker`; verify the worker pooler URL separately from migration credentials; apply during a low-traffic window; then verify Alembic head, transition trigger, RLS policies, event sequence usage, two-user ownership isolation, worker heartbeat/cancellation and private storage. No hosted changes are approved or claimed here.

Module 07 has passed local connected end-to-end verification for the fixture workflow. Module 08 training must not begin until the owner approves the hosted-readiness procedure and the remaining authenticated dashboard-session verification is completed.
## Module 07 first real Cat-vs-Dog collection demonstration — 19 December 2026

The approved live demonstration completed in an isolated local context. The first bounded attempt made 8 discovery requests and 30 download attempts but received four provider 403 responses and 30 rejected image responses, accepting zero images. No files were accepted from that attempt. The request implementation was corrected to send a descriptive application User-Agent, then a fresh bounded run was made with the same per-run limits.

Successful run manifest: .local/clasviora-storage/manifests/cat-dog-demo-57a11c269f8c427e88209d2dc20aef75.json. It made 4 discovery requests (2 Wikimedia Commons, 2 Openverse), 22 download attempts, accepted 10 cat images and 10 dog images, and rejected 2 OpenCLIP borderline/irrelevant images. All 20 accepted images were verified CC0 from Openverse; Wikimedia returned no accepted candidates. No CC BY images were automatically collected.

Cleaning policy and results: SHA-256 exact duplicate count 0; perceptual duplicate groups crossing classes or splits 0; accepted dimensions ranged from 500x375 to 1024x824; temporary download files remaining 0; every accepted manifest checksum matched its private file. OpenCLIP used batch size 1 with threshold policy target cosine similarity >= 0.18 and class margin >= 0.02. Accepted target scores ranged from 0.2476 to 0.3207 and minimum accepted margin was 0.0246. The two rejected items had margins 0.0246 and 0.0016 and were not forced into the dataset.

The actual group-aware split was train 16 (80%), validation 2 (10%) and test 2 (10%), with both classes represented in every split and no duplicate group crossing splits. The result is a small functional demonstration dataset, not a production-quality training dataset. Processing time was 18.75 seconds after model availability; no training was run. Cumulative discovery requests across the initial failed attempt and corrected fresh run were 12; each individual run stayed within the approved eight-request cap, and no further collection was performed.

The dataset is private under .local/clasviora-storage/datasets/cat-dog-demo and the manifest is private under .local/clasviora-storage/manifests. No public endpoint, hosted database mutation, hosted migration, additional weight download or production worker credential was used.

## Module 07 hosted Supabase preflight — 21 December 2026

Read-only inspection of the configured hosted Supabase database completed successfully. The connection identified PostgreSQL `17.12` and migration revision `20261218_0011`. Hosted application tables are present, but there are currently zero projects and zero processing jobs; Auth has one user, one profile and one user-role row. No hosted records were changed.

The existing API runtime identity is `clasviora_runtime`, with `INHERIT` enabled, no superuser/RLS-bypass/database-creation/role-creation/replication privileges, and non-admin membership in `image_automl_api` and `image_automl_api_write`. No `image_automl_worker` role exists yet. Hosted processing tables currently lack the `metrics` and `dataset_manifest_path` columns, worker policies, event sequence, status trigger and all migration-0012-to-0015 objects.

Compatibility blocker: hosted `projects` already has lifecycle columns `deleted_at` and `retention_expires_at`, and its current policies exclude deleted projects. Migration `20261218_0012` recreates `projects_api_write_update` without preserving the `deleted_at IS NULL` condition and creates worker project policies without a tombstone condition. It must be corrected before hosted application. The corrected migration must preserve tombstone visibility rules, explicitly set all worker role restrictions, and keep worker access limited to live project/job context.

Hosted backup availability was not inferable from PostgreSQL metadata. The owner must confirm the Supabase plan and Database > Backups page. Supabase documents daily backups for Pro/Team/Enterprise, no automatic backups for Free, and manual logical export for Free projects. Supabase backups do not include Storage API object bytes or custom-role passwords; role passwords must be reset after restoration. No backup or restore was executed during this preflight.

No hosted migration, role provisioning, project creation, worker connection, provider request, authenticated dashboard session or Module 08 work was performed.

## Module 07 — final migration security correction and backup preparation — 21 December 2026

- Corrected `20261218_0012_status_transition_guard.py` for fresh `0011 -> head` upgrades and added forward migration `20261218_0016_tombstone_worker_hardening.py` for existing `0015` databases. This preserves live-row/tombstone filtering and explicitly restricts the worker role.
- Local disposable Postgres upgraded successfully to `20261218_0016`. Focused checks passed: worker role restrictions, active worker reads/update, tombstoned project/job/class invisibility, tombstone update rejection, and processing-event RLS rejection. Existing lifecycle cancellation test: `1 passed` (one pre-existing pytest cache-permission warning).
- Hosted database was not mutated. Hosted head remains `20261218_0011`; hosted schema is not compatible with `0012-0016`, and hosted worker provisioning remains approval-gated.
- `D:\SecureBackups` was created with owner/SYSTEM ACLs. A custom-format `auth` + `public` dump was generated and `pg_restore --list` validated it, but D: cannot encrypt new files and no usable current-user encryption certificate/tool was available. Unprotected dump artifacts were removed; a protected backup is blocked until an approved encryption destination/tool is supplied.
- No hosted migration, role creation, provider request, email, or Module 08 work was performed.

## Module 07 — backup-encryption and fresh migration-path follow-up — 21 December 2026

- No trusted 7-Zip installation was found in the standard install locations, PATH, or registered uninstall entries. No installer was downloaded or installed. AES-256 backup creation is therefore awaiting owner approval to install the official stable 7-Zip release after authenticity verification.
- The missing fresh-path check was completed locally in a new disposable database: auth harness objects were prepared, the complete Alembic chain was applied from an empty database through `20261218_0016`, and the resulting checks confirmed head `0016`, two preserved Auth harness users, one restricted worker role, the worker policy, API project-write policy and status trigger. The existing `0015 -> 0016` incremental database remains separately verified.
- No hosted migration, worker login, hosted configuration, hosted project/account mutation or Module 08 work was performed.

- Owner approved 7-Zip installation. Official 7-Zip 26.06 x64 was downloaded from the URL listed on 7-zip.org; the official GitHub release digest matched SHA-256 `9B697F65ECC2D9B0152F5EE96D72DDE522A7827690349D9307935DACF40F42EC`. The installed binary reports 7-Zip 26.06 x64. The installer was not Authenticode-signed, so release-digest verification was used.
- The interactive archive attempt did not produce a `.7z` file. The temporary plaintext dump and failed artifacts were removed. No encrypted backup is currently retained and no hosted changes were made.

## Targeted public website video correction — 21 December 2026

- Corrected the homepage video integration without changing unrelated sections: the demo video remains inside `FinalCta`, the hero reads only `NEXT_PUBLIC_HERO_VIDEO_URL`, the CTA demo reads only `NEXT_PUBLIC_DEMO_VIDEO_URL`, the obsolete standalone demo component was removed, and `id="demo"` appears exactly once on the CTA.
- With both video sources unset, a production-browser probe observed exactly one demo anchor, zero video elements, zero media requests and zero failed media requests. The hero and demonstration frames therefore remain pure black reserved frames with no placeholder text or fake controls.
- `npm run typecheck --script-shell=powershell`: passed.
- `npm run lint --script-shell=powershell`: passed.
- `npm run build --script-shell=powershell`: passed.
- `npm run test:e2e --script-shell=powershell`: `7 passed, 0 failed`, including public routes, navigation, theme persistence, mobile overflow, reduced motion, safe redirects, contact links and video-only behavior.
- No hosted database changes, package installations, model-weight downloads, commits, pushes or deployment were performed.

## Hero typography restoration — 21 December 2026

- Restored the earlier animated `CLASVIORA` typewriter/caret typography overlay inside the hero frame using the existing hero visual styles. Reduced-motion users receive the completed word without the typing animation. The hero continues to use only `NEXT_PUBLIC_HERO_VIDEO_URL`; the CTA continues to use only `NEXT_PUBLIC_DEMO_VIDEO_URL`.
- The overlay uses an accessible level-two heading so `Build Intelligence. Not Code.` remains the page’s single primary heading.
- TypeScript, ESLint and production build passed. Public browser checks passed `4/4` on the rebuilt production server. The combined auth/public suite was `6 passed, 1 failed`; the single failure was the pre-existing `NEXT_PUBLIC_SITE_URL` origin mismatch because the isolated server ran on port `3003` while the build points to port `3000`, not a hero or CTA failure.
