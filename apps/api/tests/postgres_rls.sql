-- Run with psql -v ON_ERROR_STOP=1 after the Alembic upgrade.
DO $$
BEGIN
    IF (SELECT count(*) FROM public.profiles) <> 2 OR
       (SELECT count(*) FROM public.user_roles WHERE role = 'user') <> 2 OR
       (SELECT full_name FROM public.profiles WHERE id = '11111111-1111-4111-8111-111111111111') <> 'First User' THEN
        RAISE EXCEPTION 'signup/backfill profile contract failed';
    END IF;
END $$;

INSERT INTO auth.users (id, raw_user_meta_data)
VALUES ('33333333-3333-4333-8333-333333333333', '{"full_name":"Third User"}');
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM public.profiles WHERE id = '33333333-3333-4333-8333-333333333333') OR
       NOT EXISTS (SELECT 1 FROM public.user_roles WHERE user_id = '33333333-3333-4333-8333-333333333333' AND role = 'user') THEN
        RAISE EXCEPTION 'signup trigger failed';
    END IF;
END $$;

SET ROLE authenticated;
SELECT set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', false);
DO $$
BEGIN
    IF (SELECT count(*) FROM public.profiles) <> 1 OR
       (SELECT count(*) FROM public.user_roles) <> 1 OR
       EXISTS (SELECT 1 FROM public.profiles WHERE id = '22222222-2222-4222-8222-222222222222') THEN
        RAISE EXCEPTION 'user one crossed ownership boundary';
    END IF;
    BEGIN
        UPDATE public.user_roles SET role = 'admin';
        RAISE EXCEPTION 'role escalation unexpectedly allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;

SELECT set_config('request.jwt.claim.sub', '22222222-2222-4222-8222-222222222222', false);
DO $$
BEGIN
    IF (SELECT count(*) FROM public.profiles) <> 1 OR
       EXISTS (SELECT 1 FROM public.profiles WHERE id = '11111111-1111-4111-8111-111111111111') THEN
        RAISE EXCEPTION 'user two crossed ownership boundary';
    END IF;
END $$;
RESET ROLE;

SET ROLE image_automl_api;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$
BEGIN
    IF (SELECT count(*) FROM public.profiles) <> 1 OR
       (SELECT count(*) FROM public.user_roles) <> 1 THEN
        RAISE EXCEPTION 'API role ownership policy failed';
    END IF;
    BEGIN
        UPDATE public.profiles SET full_name = 'tampered';
        RAISE EXCEPTION 'API write unexpectedly allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
RESET ROLE;

SET ROLE anon;
DO $$
BEGIN
    BEGIN
        PERFORM count(*) FROM public.profiles;
        RAISE EXCEPTION 'anonymous profile read unexpectedly allowed';
    EXCEPTION WHEN insufficient_privilege THEN NULL;
    END;
END $$;
RESET ROLE;

SELECT 'RLS PASS: backfill, trigger, two users, role denial, API scope, anon denial' AS result;
