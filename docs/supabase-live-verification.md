# Supabase live verification checklist

This checklist is the release gate for hosted authentication and ownership checks. It records owner actions that cannot be proven by local tests.

## 1. Web environment

Copy `apps/web/.env.example` to the ignored `apps/web/.env.local` and set:

- `NEXT_PUBLIC_SUPABASE_URL`: Supabase project URL.
- `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`: browser publishable key.
- `NEXT_PUBLIC_SITE_URL`: exact deployed HTTPS origin.
- `AUTH_RECOVERY_SIGNING_SECRET`: random server-only value of at least 32 characters.
- `API_BASE_URL`: private FastAPI origin reachable by the web server.
- `NEXT_PUBLIC_DEMO_VIDEO_URL`: optional hosted demo video.

Do not put a service-role key in the browser or commit `.env.local`.

## 2. Supabase Auth settings

- Enable email confirmation.
- Set Site URL to the exact `NEXT_PUBLIC_SITE_URL`.
- Add only the required callback URL: `${NEXT_PUBLIC_SITE_URL}/auth/callback`.
- Configure confirmation email to use `/auth/callback?token_hash={{ .TokenHash }}&type=email`.
- Configure recovery email to use `/auth/callback?token_hash={{ .TokenHash }}&type=recovery`.
- Enable asymmetric JWT signing and keep the audience as `authenticated`.
- Configure SMTP or verified email capacity and verify the sender domain.
- If Google is enabled, configure the Google client and the Supabase provider callback exactly as shown by Supabase.

## 3. Database and API

- Back up the hosted database.
- Apply all Alembic migrations using an authorized migration credential.
- Create the separate least-privilege API login described in `docs/auth_contract.md`.
- Set `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_JWT_AUDIENCE`, `API_ALLOWED_HOSTS`, and `DATABASE_URL` for FastAPI.
- Confirm the API does not use a service-role key or a migration connection at runtime.

## 4. Two-account verification matrix

Use two verified accounts, A and B:

1. Register A and B; confirm both emails; verify resend is rate-limited and safe.
2. Sign in and sign out each account; refresh the browser and confirm the session persists only for the intended account.
3. Request recovery for A, complete the reset, and confirm the old password fails.
4. Reuse or alter the recovery link and confirm it is rejected.
5. Sign in with Google and verify the callback returns only to the internal dashboard path.
6. Create or seed a project owned by A; confirm B cannot read, update, cancel, retry, or delete it.
7. Confirm A can read and update only A-owned records.
8. Sign out globally, revoke the session, and confirm protected requests fail after token expiry/revocation behavior is observed.

Record timestamps, account labels (not passwords), URLs, expected result, observed result, and evidence in the deployment test record.

## Current local evidence

- Web typecheck, lint, frontend tests, and production build pass locally.
- API auth/profile tests pass locally: 7 passed; 5 PostgreSQL-dependent cases were skipped because hosted Supabase verification was not performed.
- No hosted Supabase, SMTP, Google OAuth, production redirect, or two-account RLS result is claimed until the owner completes the matrix above.
