"""Allow only the account-deletion path to tombstone active projects."""

from alembic import op


revision = "20261221_0030"
down_revision = "20261221_0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE POLICY projects_api_write_tombstone ON public.projects FOR UPDATE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND deleted_at IS NULL) WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND deleted_at IS NOT NULL)")


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS projects_api_write_tombstone ON public.projects")
