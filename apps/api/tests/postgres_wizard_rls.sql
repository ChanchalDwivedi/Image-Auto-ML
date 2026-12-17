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
    UPDATE public.projects SET status = 'queued';
    RAISE EXCEPTION 'status transition unexpectedly allowed';
  EXCEPTION WHEN insufficient_privilege THEN NULL; END;
END $$;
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
SELECT 'WIZARD RLS PASS: two owners, draft writes, status denial, class isolation' AS result;
