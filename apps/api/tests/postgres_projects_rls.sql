-- Run after both Alembic migrations in an isolated database with postgres_bootstrap.sql.
INSERT INTO public.projects (id, owner_id, name, status) VALUES
  ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', '11111111-1111-4111-8111-111111111111', 'One project', 'draft'),
  ('cccccccc-cccc-4ccc-8ccc-cccccccccccc', '11111111-1111-4111-8111-111111111111', 'Another project', 'processing'),
  ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', '22222222-2222-4222-8222-222222222222', 'Two project', 'completed');
INSERT INTO public.project_classes (project_id, name, description) VALUES
  ('aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa', 'Cat', 'Domestic cat'),
  ('bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb', 'Dog', 'Domestic dog');

SET ROLE authenticated;
SELECT set_config('request.jwt.claim.sub', '11111111-1111-4111-8111-111111111111', false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 2 OR (SELECT count(*) FROM public.project_classes) <> 1 THEN
    RAISE EXCEPTION 'first user project isolation failed';
  END IF;
  BEGIN
    UPDATE public.projects SET status = 'completed';
    RAISE EXCEPTION 'authenticated project write unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
SELECT set_config('request.jwt.claim.sub', '22222222-2222-4222-8222-222222222222', false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 1 OR (SELECT count(*) FROM public.project_classes) <> 1 THEN
    RAISE EXCEPTION 'second user project isolation failed';
  END IF;
END $$;
RESET ROLE;

SET ROLE image_automl_api;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 2 OR (SELECT count(*) FROM public.project_classes) <> 1 THEN
    RAISE EXCEPTION 'API read ownership failed';
  END IF;
END $$;
RESET ROLE;

SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
UPDATE public.profiles SET full_name = 'Updated User One' WHERE id = '11111111-1111-4111-8111-111111111111';
INSERT INTO public.user_preferences (user_id, theme, sidebar_collapsed, reduced_motion)
VALUES ('11111111-1111-4111-8111-111111111111', 'dark', true, false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.user_preferences) <> 1 OR
     (SELECT full_name FROM public.profiles WHERE id = '11111111-1111-4111-8111-111111111111') <> 'Updated User One' THEN
    RAISE EXCEPTION 'API write ownership failed';
  END IF;
  BEGIN
    INSERT INTO public.user_preferences (user_id, theme)
    VALUES ('22222222-2222-4222-8222-222222222222', 'light');
    RAISE EXCEPTION 'cross-user preference insert unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege OR check_violation THEN NULL; END;
  BEGIN
    UPDATE public.projects SET status = 'failed';
    RAISE EXCEPTION 'API project write unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;

SELECT 'PROJECT RLS PASS: two owners, classes, read role and bounded write role' AS result;
