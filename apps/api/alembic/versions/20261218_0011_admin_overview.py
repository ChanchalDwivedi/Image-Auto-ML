"""Bounded read-only aggregate function with database-enforced admin check."""

from alembic import op

revision = "20261218_0011"
down_revision = "20261218_0010"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE FUNCTION public.admin_overview_counts()
        RETURNS TABLE(user_count bigint, project_count bigint, job_count bigint, notification_count bigint)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE subject_id uuid;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN;
            END IF;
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


def downgrade() -> None:
    op.execute("DROP FUNCTION public.admin_overview_counts()")
