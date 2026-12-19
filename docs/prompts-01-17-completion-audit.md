# Prompts 01–17 completion audit

This is a source-and-evidence audit, not a new implementation or hosted end-to-end test. Existing recorded test results are distinguished from source inspection.

| Prompt | Current classification | Evidence and remaining attention |
|---|---|---|
| 01 Main agent/sub-agents | Implemented and verified | `AGENTS.md`, eight role configuration and the two-agent cap were previously validated. No product behavior is implied. |
| 02 Essential skills | Implemented and verified | Project skills and the approved skill registry were previously audited. |
| 03 Public website | Partially implemented; public smoke-tested | Public routes, branding, themes, responsive behavior, FAQ, workflow, architecture cards, contact links and removed About/Showcase routes have recorded browser/build evidence. Social preview exists at `apps/web/public/social-preview.jpg`. Current attention: `DemoVideoSection` is not mounted in `apps/web/src/app/page.tsx`; `FinalCta` independently uses `id="demo"` and `/media/hero-section.mp4`, creating a duplicate anchor and conflating the final CTA with the separate demo section. Verify the owner’s latest video-source/controller decision and run a fresh visual check. |
| 04 Authentication | Partially implemented; live pieces not fully reverified | Supabase configuration, registration, callback, password reset, Google OAuth implementation and SMTP delivery have historical evidence. A fresh corrected verification-link test, live session refresh/revocation, two-user hosted isolation and authenticated browser session remain required. |
| 05 Dashboard/layout | Partially implemented; contracts/local checks pass | Dashboard shell, profile, preferences, lifecycle UI, notifications inbox and model-detail scaffolding exist. Real authenticated browser rendering, hosted data, mobile authenticated flow and account deletion/cleanup remain unverified. |
| 06 Project creation/Gemini | Implemented locally; hosted/browser integration incomplete | Wizard contracts, validation, architecture mapping, mocked tests and one controlled Gemini request passed. A real authenticated browser wizard run, hosted persistence and worker handoff remain unverified. |
| 07 Dataset engine | Implemented and locally connected; hosted incomplete | Private Cat/Dog fixture, Celery processing, persistence, cancellation, failure, duplicate delivery and local RLS checks passed. Hosted migrations, worker login, hosted storage and hosted ownership isolation remain pending. |
| 08 Training | Missing as an end-to-end feature | `apps/api/app/ml/training.py` currently provides configuration/resource contracts, not a training task, checkpoint persistence or real training lifecycle. |
| 09 Evaluation/comparison | Partially implemented scaffolding | Evaluation schemas/readers and comparison UI exist, but no verified same-run multi-model evaluation with persisted real metrics is recorded. |
| 10 Individual model dashboard | Partially implemented scaffolding | Model-detail UI and typed readers exist, but real trained-model records, measured metrics, confusion data and cross-account browser verification are absent. |
| 11 Downloads/reports | Partially implemented; artifact generation unavailable | Status readers exist, but export requests return `503` when the worker is unavailable (`apps/api/app/api/v1/exports.py`) and no verified artifact/package/PDF generation is recorded. |
| 12 Prediction playground | Partially implemented; unavailable without artifacts | Upload validation and inference contracts exist, but model selection/inference requires a verified model artifact; no real inference, cleanup and feedback flow is recorded. |
| 13 Project management/retention | Partially implemented | Rename/delete/cancel/retry foundations and tombstone protections exist. Durable cleanup, retention scheduler, account deletion, artifact cleanup and race/recovery tests remain incomplete or unverified. |
| 14 AI assistant/chatbot | Partially implemented; backend/live behavior incomplete | UI, ownership boundaries and Gemini adapter integration exist. The UI explicitly reports the assistant as not configured (`apps/web/src/components/assistant/assistant-ui.tsx:43,59`); live bounded assistant conversation, quota, retention and injection tests remain outstanding. |
| 15 VIORA robot | Partially implemented and locally smoke-tested | Launcher, reactions, reduced motion and collision behavior are present. Full event coverage, persistence/preferences, performance and mobile/device verification remain incomplete. |
| 16 PWA/notifications | Partially implemented | Manifest, service worker and in-app notification inbox exist. Web Push/VAPID, notification producers, device testing, authenticated offline isolation and install verification remain missing. |
| 17 Administration/monitoring | Partially implemented | Admin overview and authorization tests exist. User/job controls, resource monitoring, provider accounting, audit logs, suspension, settings and alerting are explicitly unavailable (`apps/web/src/components/dashboard/admin-overview.tsx:14`). |

## End-to-end readiness

Verified or substantially evidenced:

- Public production-browser smoke suite: recorded `7/7`.
- Frontend unit/contract, lint, typecheck and production build: recorded passing.
- API regression and local connected dataset fixture: recorded passing with one skipped infrastructure-dependent test.
- Local migration paths: fresh `0011 -> 0016` and incremental `0015 -> 0016` verified.

Still required before claiming the website works end to end:

1. Complete a protected live/hosted auth session: registration, email callback, login, refresh, logout/revocation and safe redirects.
2. Apply hosted migrations only after a verified encrypted backup, then provision and separately verify the worker runtime.
3. Run an authenticated browser wizard flow through persisted project, Gemini analysis, queue, worker, SSE/reconnect, refresh, cancellation and failure.
4. Implement and verify training, evaluation, model detail, exports/reports and playground against real persisted artifacts.
5. Verify retention/deletion cleanup, assistant live behavior, VIORA event coverage, PWA installation and notifications.
6. The duplicate `demo` anchor issue was corrected in the targeted public-site follow-up. Per the owner’s latest design decision, the demonstration video remains inside the final CTA rather than as a separate section; it uses `NEXT_PUBLIC_DEMO_VIDEO_URL` independently from the hero.

## Targeted homepage video correction

- `apps/web/src/app/page.tsx` renders the hero and the CTA-contained demonstration video as the two independent video areas; the obsolete unused standalone demo component was removed.
- `id="demo"` appears exactly once on the demonstration section. `Watch Demo` targets that section.
- With both video environment variables unset, the production browser check observed zero video elements, zero media requests and zero failed media requests; both reserved frames remain black and empty.
- Verification: TypeScript passed; ESLint passed; production build passed; public/auth browser smoke suite passed `7/7`; viewport/reduced-motion/theme/route checks passed within that suite.
- Owner-directed follow-up restored the earlier animated `CLASVIORA` typewriter/caret typography overlay inside the hero frame, with reduced-motion completion behavior. The main hero title remains the only page `h1`; the overlay is an accessible level-two heading.

No hosted mutation, deployment or Module 08 work is authorized by this audit.
