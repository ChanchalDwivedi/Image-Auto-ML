"""Add bounded read-only administration monitoring aggregates."""

from alembic import op


revision = "20261221_0022"
down_revision = "20261221_0021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.admin_overview_counts()")
    op.execute("""
        CREATE FUNCTION public.admin_overview_counts()
        RETURNS TABLE(
            user_count bigint,
            project_count bigint,
            job_count bigint,
            notification_count bigint,
            queue_depth bigint,
            active_job_count bigint,
            storage_bytes bigint,
            retention_due_count bigint,
            audit_event_count bigint
        )
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE subject_id uuid;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN;
            END IF;
            INSERT INTO public.admin_audit_events (actor_user_id, action, resource_type, metadata)
            VALUES (subject_id, 'admin_overview.read', 'admin_overview', '{}'::jsonb);
            RETURN QUERY SELECT
                (SELECT count(*) FROM public.profiles),
                (SELECT count(*) FROM public.projects WHERE deleted_at IS NULL),
                (SELECT count(*) FROM public.processing_jobs),
                (SELECT count(*) FROM public.notifications),
                (SELECT count(*) FROM public.processing_jobs WHERE status = 'queued'),
                (SELECT count(*) FROM public.processing_jobs WHERE status = 'processing'),
                ((SELECT COALESCE(sum(size_bytes), 0) FROM public.model_artifacts WHERE status = 'ready') +
                    (SELECT COALESCE(sum(size_bytes), 0) FROM public.generated_reports WHERE status = 'ready'))::bigint,
                (SELECT count(*) FROM public.model_artifacts WHERE status = 'ready' AND expires_at IS NOT NULL AND expires_at <= now()) +
                    (SELECT count(*) FROM public.projects WHERE retention_expires_at IS NOT NULL AND retention_expires_at <= now()) +
                    (SELECT count(*) FROM public.chat_sessions WHERE expires_at <= now()),
                (SELECT count(*) FROM public.admin_audit_events);
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_overview_counts() FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_overview_counts() TO image_automl_api")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.admin_overview_counts()")
    op.execute("""
        CREATE FUNCTION public.admin_overview_counts()
        RETURNS TABLE(user_count bigint, project_count bigint, job_count bigint, notification_count bigint)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE subject_id uuid;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN RETURN; END IF;
            RETURN QUERY SELECT
                (SELECT count(*) FROM public.profiles),
                (SELECT count(*) FROM public.projects WHERE deleted_at IS NULL),
                (SELECT count(*) FROM public.processing_jobs),
                (SELECT count(*) FROM public.notifications);
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_overview_counts() FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_overview_counts() TO image_automl_api")
