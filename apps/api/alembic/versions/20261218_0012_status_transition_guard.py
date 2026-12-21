"""Separate controlled project status transitions from draft editing."""

from alembic import op


revision = "20261218_0012"
down_revision = "20261218_0011"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # API admission may move an owned retryable draft into the queue. It may not
    # use the same column privilege to mark a project completed or failed.
    op.execute("""
        DROP POLICY IF EXISTS projects_api_write_update ON public.projects;
        CREATE POLICY projects_api_write_update ON public.projects
        FOR UPDATE TO image_automl_api_write
        USING (
            owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
            AND deleted_at IS NULL
            AND status IN ('draft', 'failed', 'cancelled')
        )
        WITH CHECK (
            owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
            AND status IN ('draft', 'failed', 'cancelled', 'queued')
        )
    """)

    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'image_automl_worker') THEN
                CREATE ROLE image_automl_worker NOLOGIN NOINHERIT NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION;
            ELSE
                IF EXISTS (
                    SELECT 1 FROM pg_roles
                    WHERE rolname = 'image_automl_worker'
                      AND (rolcanlogin OR rolsuper OR rolinherit OR rolcreaterole
                           OR rolcreatedb OR rolreplication OR rolbypassrls)
                ) THEN
                    RAISE EXCEPTION 'image_automl_worker role already exists with unsafe attributes'
                        USING ERRCODE = '42501';
                END IF;
            END IF;
        END $$
    """)
    op.execute("GRANT USAGE ON SCHEMA public TO image_automl_worker")
    op.execute("GRANT SELECT ON public.projects, public.project_classes, public.project_analyses TO image_automl_worker")
    op.execute("GRANT UPDATE (status, updated_at) ON public.projects TO image_automl_worker")
    op.execute("GRANT SELECT, UPDATE (status, stage, completed_count, total_count, activity, started_at, finished_at, heartbeat_at, attempt, error_code, error_message, updated_at) ON public.processing_jobs TO image_automl_worker")
    op.execute("GRANT INSERT ON public.processing_events TO image_automl_worker")

    op.execute("""
        CREATE OR REPLACE FUNCTION public.enforce_project_status_transition()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF NEW.status = OLD.status THEN
                RETURN NEW;
            END IF;

            IF current_user = 'image_automl_api_write'
               AND OLD.status IN ('draft', 'failed', 'cancelled')
               AND NEW.status = 'queued' THEN
                RETURN NEW;
            END IF;

            IF current_user = 'image_automl_worker'
               AND (
                   (OLD.status = 'queued' AND NEW.status = 'processing')
                   OR (OLD.status = 'processing' AND NEW.status IN ('completed', 'partially_completed', 'failed', 'cancelled'))
                   OR (OLD.status IN ('failed', 'cancelled') AND NEW.status = 'queued')
               ) THEN
                RETURN NEW;
            END IF;

            RAISE EXCEPTION 'Unauthorized project status transition'
                USING ERRCODE = '42501';
        END;
        $$
    """)
    op.execute("DROP TRIGGER IF EXISTS enforce_project_status_transition ON public.projects")
    op.execute("""
        CREATE TRIGGER enforce_project_status_transition
        BEFORE UPDATE OF status ON public.projects
        FOR EACH ROW EXECUTE FUNCTION public.enforce_project_status_transition()
    """)
    op.execute("REVOKE ALL ON FUNCTION public.enforce_project_status_transition() FROM PUBLIC")

    worker_project = "id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid AND deleted_at IS NULL"
    worker_job = "id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid"
    worker_project_row = "project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.deleted_at IS NULL)"
    op.execute(f"CREATE POLICY projects_worker_read ON public.projects FOR SELECT TO image_automl_worker USING ({worker_project})")
    op.execute(f"CREATE POLICY projects_worker_update ON public.projects FOR UPDATE TO image_automl_worker USING ({worker_project}) WITH CHECK ({worker_project})")
    op.execute(f"CREATE POLICY classes_worker_read ON public.project_classes FOR SELECT TO image_automl_worker USING ({worker_project_row})")
    op.execute(f"CREATE POLICY analyses_worker_read ON public.project_analyses FOR SELECT TO image_automl_worker USING ({worker_project_row})")
    op.execute(f"CREATE POLICY processing_jobs_worker_update ON public.processing_jobs FOR UPDATE TO image_automl_worker USING ({worker_job} AND {worker_project_row}) WITH CHECK ({worker_job} AND {worker_project_row})")
    op.execute(f"CREATE POLICY processing_events_worker_insert ON public.processing_events FOR INSERT TO image_automl_worker WITH CHECK (job_id = NULLIF(current_setting('app.worker_job_id', true), '')::uuid AND {worker_project_row})")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS processing_events_worker_insert ON public.processing_events")
    op.execute("DROP POLICY IF EXISTS processing_jobs_worker_update ON public.processing_jobs")
    op.execute("DROP POLICY IF EXISTS analyses_worker_read ON public.project_analyses")
    op.execute("DROP POLICY IF EXISTS classes_worker_read ON public.project_classes")
    op.execute("DROP POLICY IF EXISTS projects_worker_update ON public.projects")
    op.execute("DROP POLICY IF EXISTS projects_worker_read ON public.projects")
    op.execute("DROP TRIGGER IF EXISTS enforce_project_status_transition ON public.projects")
    op.execute("DROP FUNCTION IF EXISTS public.enforce_project_status_transition()")
    op.execute("DROP ROLE IF EXISTS image_automl_worker")
    op.execute("""
        DROP POLICY IF EXISTS projects_api_write_update ON public.projects;
        CREATE POLICY projects_api_write_update ON public.projects
        FOR UPDATE TO image_automl_api_write
        USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND status = 'draft')
        WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND status = 'draft')
    """)
