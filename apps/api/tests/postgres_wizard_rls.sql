-- Disposable Postgres after auth stub and Alembic head; no hosted data.
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '11111111-1111-4111-8111-111111111111', false);
INSERT INTO public.projects (id, owner_id, name)
VALUES ('dddddddd-dddd-4ddd-8ddd-dddddddddddd', '11111111-1111-4111-8111-111111111111', 'Pets');
INSERT INTO public.project_classes (project_id, position, name, description) VALUES
  ('dddddddd-dddd-4ddd-8ddd-dddddddddddd', 0, 'Cat', 'A domestic cat with whiskers and pointed ears'),
  ('dddddddd-dddd-4ddd-8ddd-dddddddddddd', 1, 'Dog', 'A domestic dog with a visible snout and ears');
UPDATE public.projects SET selected_architectures = ARRAY['ResNet50','MobileNetV3-Large']::text[]
WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd';
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 1 OR (SELECT count(*) FROM public.project_classes) <> 2 THEN
    RAISE EXCEPTION 'owner draft write failed';
  END IF;
  BEGIN
    INSERT INTO public.projects (owner_id, name)
    VALUES ('22222222-2222-4222-8222-222222222222', 'Cross owner');
    RAISE EXCEPTION 'cross-owner insert unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
  BEGIN
    UPDATE public.projects SET status = 'completed';
    RAISE EXCEPTION 'API writer invalid transition unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
  IF (SELECT status FROM public.projects WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd') <> 'draft' THEN
    RAISE EXCEPTION 'denied API transition changed project state';
  END IF;
  UPDATE public.projects SET status = 'queued';
  IF (SELECT status FROM public.projects WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd') <> 'queued' THEN
    RAISE EXCEPTION 'authorized draft to queued transition failed';
  END IF;
END $$;
RESET ROLE;

INSERT INTO public.processing_jobs (id, project_id, idempotency_key, status, stage, input_snapshot)
VALUES ('eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', 'dddddddd-dddd-4ddd-8ddd-dddddddddddd', 'wizard-status-guard', 'queued', 'queued', '{}'::jsonb);
SET ROLE image_automl_worker;
SELECT set_config('app.worker_project_id', 'dddddddd-dddd-4ddd-8ddd-dddddddddddd', false);
SELECT set_config('app.worker_job_id', 'eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee', false);
UPDATE public.projects SET status = 'processing';
UPDATE public.projects SET status = 'completed';
DO $$ BEGIN
  BEGIN
    UPDATE public.projects SET status = 'draft';
    RAISE EXCEPTION 'worker invalid transition unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
  IF (SELECT status FROM public.projects WHERE id = 'dddddddd-dddd-4ddd-8ddd-dddddddddddd') <> 'completed' THEN
    RAISE EXCEPTION 'denied transition changed project state';
  END IF;
END $$;
RESET ROLE;
SET ROLE image_automl_api_write;
SELECT set_config('app.verified_user_id', '22222222-2222-4222-8222-222222222222', false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 0 OR (SELECT count(*) FROM public.project_classes) <> 0 THEN
    RAISE EXCEPTION 'second user read crossed owner boundary';
  END IF;
  BEGIN
    INSERT INTO public.project_classes (project_id, position, name, description)
    VALUES ('dddddddd-dddd-4ddd-8ddd-dddddddddddd', 2, 'Other', 'A visible animal from another account');
    RAISE EXCEPTION 'cross-owner class insert unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
RESET ROLE;
SET ROLE authenticated;
SELECT set_config('request.jwt.claim.sub', '22222222-2222-4222-8222-222222222222', false);
DO $$ BEGIN
  IF (SELECT count(*) FROM public.projects) <> 0 OR (SELECT count(*) FROM public.project_classes) <> 0 THEN
    RAISE EXCEPTION 'direct RLS crossed owner boundary';
  END IF;
END $$;
RESET ROLE;
DO $$
DECLARE
  role_row record;
BEGIN
  SELECT rolcanlogin, rolsuper, rolbypassrls, rolcreatedb, rolcreaterole
    INTO role_row FROM pg_roles WHERE rolname = 'image_automl_worker';
  IF role_row IS NULL OR role_row.rolcanlogin OR role_row.rolsuper OR role_row.rolbypassrls
     OR role_row.rolcreatedb OR role_row.rolcreaterole THEN
    RAISE EXCEPTION 'worker role is not least privilege';
  END IF;
  IF NOT has_table_privilege('image_automl_worker', 'public.projects', 'SELECT')
     OR NOT has_column_privilege('image_automl_worker', 'public.projects', 'status', 'UPDATE')
     OR NOT has_column_privilege('image_automl_worker', 'public.projects', 'updated_at', 'UPDATE')
     OR has_table_privilege('image_automl_worker', 'public.projects', 'DELETE')
     OR NOT has_table_privilege('image_automl_worker', 'public.processing_events', 'INSERT') THEN
    RAISE EXCEPTION 'worker grants are not bounded';
  END IF;
END $$;
RESET ROLE;
SELECT 'WIZARD RLS PASS: ownership, API admission, worker transitions, invalid transition denial, worker least privilege, class isolation' AS result;
