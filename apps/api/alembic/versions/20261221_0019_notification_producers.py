"""Durable deduplicated lifecycle notifications from trusted producers."""

from alembic import op
import sqlalchemy as sa

revision = "20261221_0019"
down_revision = "20261221_0018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("notifications", sa.Column("event_key", sa.String(160), nullable=True), schema="public")
    op.create_unique_constraint("notifications_user_event_unique", "notifications", ["user_id", "event_key"], schema="public")
    # PostgreSQL table-level INSERT privilege is required even when the
    # producer supplies only the explicitly listed columns. RLS remains the
    # authorization boundary and limits project scope to the worker context.
    op.execute("GRANT INSERT ON public.notifications TO image_automl_worker")
    op.execute("GRANT SELECT (user_id, project_id, event_key) ON public.notifications TO image_automl_worker")
    op.execute("""
        CREATE POLICY notifications_worker_dedupe_read ON public.notifications
        FOR SELECT TO image_automl_worker
        USING (project_id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid)
    """)
    op.execute("""
        CREATE POLICY notifications_worker_insert ON public.notifications
        FOR INSERT TO image_automl_worker
        WITH CHECK (
            EXISTS (
                SELECT 1 FROM public.projects p
                WHERE p.id = project_id
                  AND p.id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
            )
        )
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS notifications_worker_dedupe_read ON public.notifications")
    op.execute("DROP POLICY IF EXISTS notifications_worker_insert ON public.notifications")
    op.drop_constraint("notifications_user_event_unique", "notifications", schema="public", type_="unique")
    op.drop_column("notifications", "event_key", schema="public")
