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
