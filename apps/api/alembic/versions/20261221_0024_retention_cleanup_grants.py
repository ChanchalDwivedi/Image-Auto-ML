"""Give the retention worker the minimum read scope needed for bounded deletion."""

from alembic import op


revision = "20261221_0024"
down_revision = "20261221_0023"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # DELETE ... WHERE ... IN (SELECT ... LIMIT ...) requires SELECT on the
    # bounded key columns. The policy still exposes only already-expired rows;
    # active conversations remain invisible to the worker.
    op.execute("GRANT SELECT (id, expires_at) ON public.chat_sessions TO image_automl_worker")
    op.execute("""
        CREATE POLICY chat_sessions_worker_cleanup_read ON public.chat_sessions
        FOR SELECT TO image_automl_worker USING (expires_at <= now())
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS chat_sessions_worker_cleanup_read ON public.chat_sessions")
    op.execute("REVOKE SELECT (id, expires_at) ON public.chat_sessions FROM image_automl_worker")
