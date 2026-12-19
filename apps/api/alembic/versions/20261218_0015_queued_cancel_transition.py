"""Allow cancellation acknowledgement before a worker starts processing."""

from alembic import op

revision = "20261218_0015"
down_revision = "20261218_0014"
branch_labels = None
depends_on = None


def upgrade() -> None:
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
                   (OLD.status = 'queued' AND NEW.status IN ('processing', 'cancelled'))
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


def downgrade() -> None:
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
            IF current_user = 'image_automl_worker'
               AND ((OLD.status = 'queued' AND NEW.status = 'processing')
                 OR (OLD.status = 'processing' AND NEW.status IN ('completed', 'partially_completed', 'failed', 'cancelled'))
                 OR (OLD.status IN ('failed', 'cancelled') AND NEW.status = 'queued')) THEN RETURN NEW; END IF;
            RAISE EXCEPTION 'Unauthorized project status transition' USING ERRCODE = '42501';
        END;
        $$
    """)
