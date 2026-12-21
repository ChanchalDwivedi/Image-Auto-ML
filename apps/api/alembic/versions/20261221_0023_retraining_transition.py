"""Allow an owner to queue a controlled retraining run."""

from alembic import op


revision = "20261221_0023"
down_revision = "20261221_0022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        DROP POLICY IF EXISTS projects_api_write_update ON public.projects;
        CREATE POLICY projects_api_write_update ON public.projects
        FOR UPDATE TO image_automl_api_write
        USING (
            owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
            AND deleted_at IS NULL
            AND status IN ('draft', 'failed', 'cancelled', 'completed')
        )
        WITH CHECK (
            owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
            AND status IN ('draft', 'failed', 'cancelled', 'queued')
        )
    """)
    op.execute("""
        CREATE OR REPLACE FUNCTION public.enforce_project_status_transition()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF NEW.status = OLD.status THEN RETURN NEW; END IF;
            IF current_user = 'image_automl_api_write'
               AND OLD.status IN ('draft', 'failed', 'cancelled', 'completed')
               AND NEW.status = 'queued' THEN RETURN NEW; END IF;
            IF current_user = 'image_automl_worker' AND (
                   (OLD.status = 'queued' AND NEW.status = 'processing')
                   OR (OLD.status = 'processing' AND NEW.status IN ('completed', 'partially_completed', 'failed', 'cancelled'))
                   OR (OLD.status IN ('failed', 'cancelled') AND NEW.status = 'queued')
               ) THEN RETURN NEW; END IF;
            RAISE EXCEPTION 'Unauthorized project status transition' USING ERRCODE = '42501';
        END;
        $$
    """)


def downgrade() -> None:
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
        CREATE OR REPLACE FUNCTION public.enforce_project_status_transition()
        RETURNS trigger
        LANGUAGE plpgsql
        SET search_path = pg_catalog, public
        AS $$
        BEGIN
            IF NEW.status = OLD.status THEN RETURN NEW; END IF;
            IF current_user = 'image_automl_api_write'
               AND OLD.status IN ('draft', 'failed', 'cancelled') AND NEW.status = 'queued' THEN RETURN NEW; END IF;
            IF current_user = 'image_automl_worker' AND (
                   (OLD.status = 'queued' AND NEW.status = 'processing')
                   OR (OLD.status = 'processing' AND NEW.status IN ('completed', 'partially_completed', 'failed', 'cancelled'))
                   OR (OLD.status IN ('failed', 'cancelled') AND NEW.status = 'queued')
               ) THEN RETURN NEW; END IF;
            RAISE EXCEPTION 'Unauthorized project status transition' USING ERRCODE = '42501';
        END;
        $$
    """)
