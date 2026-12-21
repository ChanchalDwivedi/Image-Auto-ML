"""Worker-scoped Web Push delivery fields and policies."""

from alembic import op
import sqlalchemy as sa

revision = "20261221_0021"
down_revision = "20261221_0020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("push_subscriptions", sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.true()), schema="public")
    op.execute("GRANT SELECT, DELETE ON public.push_subscriptions TO image_automl_worker")
    op.execute("""
        CREATE POLICY push_subscriptions_worker_delivery ON public.push_subscriptions
        FOR SELECT TO image_automl_worker
        USING (enabled AND EXISTS (
            SELECT 1 FROM public.projects p
            WHERE p.id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
              AND p.owner_id = user_id
        ))
    """)
    op.execute("""
        CREATE POLICY push_subscriptions_worker_remove ON public.push_subscriptions
        FOR DELETE TO image_automl_worker
        USING (EXISTS (
            SELECT 1 FROM public.projects p
            WHERE p.id = NULLIF(current_setting('app.worker_project_id', true), '')::uuid
              AND p.owner_id = user_id
        ))
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS push_subscriptions_worker_remove ON public.push_subscriptions")
    op.execute("DROP POLICY IF EXISTS push_subscriptions_worker_delivery ON public.push_subscriptions")
    op.drop_column("push_subscriptions", "enabled", schema="public")
