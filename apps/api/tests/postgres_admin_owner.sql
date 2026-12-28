-- Run only against a disposable local PostgreSQL database upgraded through
-- revision 20261228_0044. Never run this script against staging or production.
-- The postgres_rls.sql fixture already creates users 1111... and 2222... as
-- ordinary users. This script adds two synthetic users and role rows.

INSERT INTO auth.users (id, raw_user_meta_data) VALUES
    ('33333333-3333-4333-8333-333333333333', '{"full_name":"Owner Target"}'),
    ('44444444-4444-4444-8444-444444444444', '{"full_name":"User Target"}')
ON CONFLICT (id) DO NOTHING;

UPDATE public.user_roles
SET role = 'admin'
WHERE user_id IN (
    '11111111-1111-4111-8111-111111111111',
    '22222222-2222-4222-8222-222222222222'
);

DO $$
DECLARE
    result jsonb;
BEGIN
    IF (SELECT count(*) FROM public.user_roles
        WHERE user_id IN ('11111111-1111-4111-8111-111111111111',
                          '22222222-2222-4222-8222-222222222222')
          AND role = 'admin') <> 2 THEN
        RAISE EXCEPTION 'synthetic admin setup failed';
    END IF;

    IF has_function_privilege('anon',
        'public.admin_set_user_role(uuid,text,text)', 'EXECUTE')
       OR has_function_privilege('authenticated',
        'public.admin_set_user_role(uuid,text,text)', 'EXECUTE') THEN
        RAISE EXCEPTION 'public Supabase roles can execute role mutation RPC';
    END IF;
    IF has_function_privilege('image_automl_api',
        'public.admin_set_user_role(uuid,text,text)', 'EXECUTE')
       OR NOT has_function_privilege('image_automl_api_write',
        'public.admin_set_user_role(uuid,text,text)', 'EXECUTE') THEN
        RAISE EXCEPTION 'role mutation RPC is not limited to the write API role';
    END IF;

    IF EXISTS (
        SELECT 1 FROM pg_proc p
        JOIN pg_namespace n ON n.oid = p.pronamespace
        WHERE n.nspname = 'public' AND p.proname = 'admin_set_user_role'
          AND p.oid <> 'public.admin_set_user_role(uuid,text,text)'::regprocedure
    ) THEN
        RAISE EXCEPTION 'unexpected role mutation overload exists';
    END IF;
END $$;

-- The configured owner can promote a synthetic regular account.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
DECLARE
    result jsonb;
BEGIN
    PERFORM set_config('app.admin_owner_user_id', '', true);
    result := public.admin_set_user_role(
        '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
    );
    IF result ->> 'status' <> 'owner_not_configured' THEN
        RAISE EXCEPTION 'missing owner configuration did not fail closed: %', result;
    END IF;

    PERFORM set_config('app.admin_owner_user_id', 'not-a-uuid', true);
    result := public.admin_set_user_role(
        '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
    );
    IF result ->> 'status' <> 'owner_not_configured' THEN
        RAISE EXCEPTION 'invalid owner configuration did not fail closed: %', result;
    END IF;
    PERFORM set_config('app.admin_owner_user_id', '33333333-3333-4333-8333-333333333333', true);
    result := public.admin_set_user_role(
        '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
    );
    IF result ->> 'status' <> 'owner_not_configured' THEN
        RAISE EXCEPTION 'owner without admin role did not fail closed: %', result;
    END IF;
    PERFORM set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', true);

    result := public.admin_set_user_role(
        '44444444-4444-4444-8444-444444444444', 'admin', 'MAKE ADMIN'
    );
    IF result ->> 'status' <> 'updated' OR result ->> 'role' <> 'admin' THEN
        RAISE EXCEPTION 'configured owner promotion failed: %', result;
    END IF;
END $$;
RESET ROLE;

-- A non-owner admin cannot promote another account, even with a valid phrase.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '22222222-2222-4222-8222-222222222222', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
DECLARE
    result jsonb;
BEGIN
    result := public.admin_set_user_role(
        '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
    );
    IF result ->> 'status' <> 'owner_required' THEN
        RAISE EXCEPTION 'non-owner admin role change was not denied: %', result;
    END IF;
END $$;
RESET ROLE;

DO $$
BEGIN
    IF (SELECT role FROM public.user_roles
        WHERE user_id = '33333333-3333-4333-8333-333333333333') <> 'user' THEN
        RAISE EXCEPTION 'denied non-owner request modified role state';
    END IF;
    IF (SELECT count(*) FROM public.admin_audit_events
        WHERE action = 'admin.user.promoted'
          AND resource_id = '33333333-3333-4333-8333-333333333333') <> 0 THEN
        RAISE EXCEPTION 'denied request created a successful audit event';
    END IF;
    IF (SELECT count(*) FROM public.admin_audit_events
        WHERE actor_user_id = '11111111-1111-4111-8111-111111111111'
          AND action = 'admin.user.promoted'
          AND resource_id = '44444444-4444-4444-8444-444444444444'
          AND metadata = '{"previous_role":"user","new_role":"admin"}'::jsonb) <> 1 THEN
        RAISE EXCEPTION 'successful owner role change was not audited correctly';
    END IF;
END $$;

-- Existing role-change invariants remain enforced for the owner.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
DECLARE
    result jsonb;
BEGIN
    result := public.admin_set_user_role(
        '11111111-1111-4111-8111-111111111111', 'user', 'REMOVE ADMIN'
    );
    IF result ->> 'status' <> 'self_change_blocked' THEN
        RAISE EXCEPTION 'owner self-role protection failed: %', result;
    END IF;

    result := public.admin_set_user_role(
        '22222222-2222-4222-8222-222222222222', 'user', 'REMOVE ADMIN'
    );
    IF result ->> 'status' <> 'updated' THEN
        RAISE EXCEPTION 'owner could not demote eligible non-owner admin: %', result;
    END IF;
END $$;
RESET ROLE;

-- Non-owner administrators cannot demote another administrator, including
-- the protected owner. Authorization is checked before target-role details.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '44444444-4444-4444-8444-444444444444', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
DECLARE
    result jsonb;
BEGIN
    result := public.admin_set_user_role(
        '11111111-1111-4111-8111-111111111111', 'user', 'REMOVE ADMIN'
    );
    IF result ->> 'status' <> 'owner_required' THEN
        RAISE EXCEPTION 'non-owner admin demotion was not denied: %', result;
    END IF;
END $$;
RESET ROLE;

-- A regular user cannot act through the privileged RPC even if a database
-- transaction supplies a valid configured owner identity.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '33333333-3333-4333-8333-333333333333', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
DECLARE
    result jsonb;
BEGIN
    result := public.admin_set_user_role(
        '44444444-4444-4444-8444-444444444444', 'user', 'REMOVE ADMIN'
    );
    IF result ->> 'status' <> 'forbidden' THEN
        RAISE EXCEPTION 'regular user role change was not denied: %', result;
    END IF;
END $$;
RESET ROLE;

-- Public Supabase database roles can set custom GUCs, so test that those
-- settings alone cannot authorize a direct function call without EXECUTE.
SET ROLE authenticated;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
BEGIN
    BEGIN
        PERFORM public.admin_set_user_role(
            '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
        );
        RAISE EXCEPTION 'authenticated direct RPC unexpectedly executed';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
RESET ROLE;

SET ROLE anon;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
SELECT set_config('app.admin_owner_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
BEGIN
    BEGIN
        PERFORM public.admin_set_user_role(
            '33333333-3333-4333-8333-333333333333', 'admin', 'MAKE ADMIN'
        );
        RAISE EXCEPTION 'anonymous direct RPC unexpectedly executed';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
RESET ROLE;

DO $$
BEGIN
    IF (SELECT role FROM public.user_roles
        WHERE user_id = '11111111-1111-4111-8111-111111111111') <> 'admin' OR
       (SELECT role FROM public.user_roles
        WHERE user_id = '33333333-3333-4333-8333-333333333333') <> 'user' OR
       (SELECT role FROM public.user_roles
        WHERE user_id = '44444444-4444-4444-8444-444444444444') <> 'admin' THEN
        RAISE EXCEPTION 'denied role changes modified protected role state';
    END IF;
END $$;

SELECT 'OWNER ROLE MANAGEMENT PASS: owner allowed; non-owner and public roles denied; audit and protections checked' AS result;
