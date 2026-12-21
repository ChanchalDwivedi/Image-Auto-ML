"""Forward correction for databases that already applied 0012-0015.

Preserves lifecycle tombstones while keeping worker access bound to one live
project and job. This migration is intentionally idempotent so a fresh 0011
upgrade and an existing 0015 database converge on the same policies.
"""

from alembic import op

revision = "20261218_0016"
down_revision = "20261218_0015"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Managed Supabase rejects ALTER ROLE role-attribute statements from the
    # migration identity. Migration 0012 creates this role with these exact
    # restrictions; assert that state here instead of attempting a privileged
    # rewrite. This keeps drift fail-closed without requiring superuser DDL.
    op.execute("""
        DO $$
        DECLARE worker pg_roles%ROWTYPE;
        BEGIN
            SELECT * INTO worker FROM pg_roles WHERE rolname = 'image_automl_worker';
            IF NOT FOUND
               OR worker.rolcanlogin
               OR worker.rolsuper
               OR worker.rolinherit
               OR worker.rolcreaterole
               OR worker.rolcreatedb
               OR worker.rolreplication
               OR worker.rolbypassrls THEN
                RAISE EXCEPTION 'image_automl_worker role is missing or has unsafe attributes'
                    USING ERRCODE = '42501';
            END IF;
        END $$
    """)
    op.execute("""
        DROP POLICY IF EXISTS projects_api_write_update ON public.projects;
        CREATE POLICY projects_api_write_update ON public.projects
        FOR UPDATE TO image_automl_api_write
        USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
               AND deleted_at IS NULL
               AND status IN ('draft', 'failed', 'cancelled'))
        WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
                    AND status IN ('draft', 'failed', 'cancelled', 'queued'))
    """)
    op.execute("""
        DROP POLICY IF EXISTS projects_worker_read ON public.projects;
        CREATE POLICY projects_worker_read ON public.projects
        FOR SELECT TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid AND deleted_at IS NULL)
    """)
    op.execute("""
        DROP POLICY IF EXISTS projects_worker_update ON public.projects;
        CREATE POLICY projects_worker_update ON public.projects
        FOR UPDATE TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid AND deleted_at IS NULL)
        WITH CHECK (id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid AND deleted_at IS NULL)
    """)
    op.execute("""
        DROP POLICY IF EXISTS classes_worker_read ON public.project_classes;
        CREATE POLICY classes_worker_read ON public.project_classes
        FOR SELECT TO image_automl_worker
        USING (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
               AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
    """)
    op.execute("""
        DROP POLICY IF EXISTS analyses_worker_read ON public.project_analyses;
        CREATE POLICY analyses_worker_read ON public.project_analyses
        FOR SELECT TO image_automl_worker
        USING (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
               AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
    """)
    op.execute("""
        DROP POLICY IF EXISTS processing_jobs_worker_read ON public.processing_jobs;
        CREATE POLICY processing_jobs_worker_read ON public.processing_jobs
        FOR SELECT TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
               AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
               AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
    """)
    op.execute("""
        DROP POLICY IF EXISTS processing_jobs_worker_update ON public.processing_jobs;
        CREATE POLICY processing_jobs_worker_update ON public.processing_jobs
        FOR UPDATE TO image_automl_worker
        USING (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
               AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
               AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
        WITH CHECK (id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
                    AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
                    AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
    """)
    op.execute("""
        DROP POLICY IF EXISTS processing_events_worker_insert ON public.processing_events;
        CREATE POLICY processing_events_worker_insert ON public.processing_events
        FOR INSERT TO image_automl_worker
        WITH CHECK (job_id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid
                    AND project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
                    AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL))
    """)


def downgrade() -> None:
    raise RuntimeError("0016 is a security correction; restore the prior policies only through an approved recovery migration")
