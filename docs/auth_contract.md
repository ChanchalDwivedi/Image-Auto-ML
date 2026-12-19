# Authentication contract (implementation scope)

Source of truth: Master Project Blueprint 2.1, pages 4, 6, 16, 18, 20, and 22. This document records the bounded contract for the current auth feature; it does not change the frozen blueprint.

## Trust boundaries

- Supabase Auth owns passwords, confirmation and recovery tokens, OAuth, session refresh, and revocation. Neither Next.js nor FastAPI stores passwords or custom password hashes.
- Browser-visible configuration contains only the Supabase URL and publishable key. The canonical site origin is configured, not inferred from request headers. No service role key is used by the frontend or auth API.
- Next.js protects `/dashboard` on the server with validated Supabase identity and a fresh user status check. Auth routes accept only same-site relative continuation paths. Authenticated responses are dynamic and must not be publicly cached.
- FastAPI accepts an access token only in `Authorization: Bearer`. It validates signature against the configured Supabase project's asymmetric JWKS, permitted algorithm, issuer, audience, expiry, and subject. It derives the profile lookup user ID solely from the verified subject. A missing or invalid token fails closed with a generic error.
- PostgreSQL `auth.users` is the identity source. `profiles` and `user_roles` use its UUID. Direct client queries are constrained by RLS; the API applies the same user ownership rule. Users cannot grant themselves an elevated role.

## API and page contract

| Surface | Input | Successful result | Failure |
| --- | --- | --- | --- |
| Supabase registration/login/reset/Google | Validated form values or provider redirect | Supabase-managed pending verification or session | Generic safe message; no account enumeration |
| `/auth/callback` | Supabase PKCE code or token hash and validated internal `next` | OAuth code establishes a session; confirmation establishes a signed success state and preserves only an existing session; verified recovery token hash establishes a short-lived reset session | Error page/state with retry navigation; never external redirect |
| `/dashboard` | SSR session cookie | Minimal profile and current account status; no invented project counts | Redirect to login if unauthenticated; verification gate if email unconfirmed; safe error if API unavailable |
| `GET /api/v1/profile` | Verified Bearer token | Own ID, name, confirmed email, role and creation time | `401` invalid/expired token; `403` unverified email; `404` absent own profile; safe `503` for unavailable database |
| `GET /health` | None | Liveness only | No private configuration in response |

The public-site guest demo remains browser-only. The minimal dashboard has no project data until the project feature exists. Login, signup, recovery, resend, and OAuth depend on owner-provided Supabase configuration. Email delivery, Google consent, actual refresh/revocation timing, and cross-user denial must be verified against the configured service before launch; local mocks cannot establish those outcomes.

The recovery marker is signed, bound to the verified user, and expires after ten minutes. A `code` plus untrusted `type=recovery` cannot create it. Confirmation success uses a separate signed, ten-minute marker bound to the verified user; only a session that existed before the confirmation callback is preserved, so a forwarded link cannot silently sign a browser into the recipient's account. The owner must configure Supabase's Confirm signup and Reset password templates to send token hashes to `/auth/callback`.

## Required owner configuration

- Supabase project URL and publishable key, Auth email confirmation enabled, asymmetric JWT signing keys, exact Site URL and redirect allowlist, and a PostgreSQL connection with least-privilege credentials for the API. Apply the Alembic migration using an authorized migration credential. Create a separate API login that may assume the migration's SELECT-only `image_automl_api` role; grant both existing application roles to that login with `SET TRUE` and without `ADMIN OPTION`; never use the migration credential at runtime.
- SMTP or verified Supabase email capacity and Google OAuth client configuration if those flows will be enabled. Configure confirmation and recovery templates to return to the documented callback route.
- An HTTPS canonical site origin for deployed use and a server-only random recovery signing secret (at least 32 characters). Keep credentials in local ignored environment files or a secret manager, never in Git.
