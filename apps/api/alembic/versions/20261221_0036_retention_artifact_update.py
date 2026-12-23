"""Permit scheduled cleanup to expire only already-due ready artifacts."""

from alembic import op


revision = "20261221_0036"
down_revision = "20261221_0035"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        """
        CREATE POLICY model_artifacts_retention_expire ON public.model_artifacts
        FOR UPDATE TO image_automl_worker
        USING (status = 'ready' AND expires_at IS NOT NULL AND expires_at <= now())
        WITH CHECK (status = 'expired' AND storage_path IS NULL)
        """
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS model_artifacts_retention_expire ON public.model_artifacts")
