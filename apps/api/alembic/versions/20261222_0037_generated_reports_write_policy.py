"""Allow the API write role to create only owner-scoped report rows."""

from alembic import op


revision = "20261222_0037"
down_revision = "20261221_0036"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
        CREATE POLICY generated_reports_api_insert ON public.generated_reports
        FOR INSERT TO image_automl_api_write
        WITH CHECK (EXISTS (
            SELECT 1 FROM public.projects p
            WHERE p.id = project_id
              AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
              AND p.deleted_at IS NULL
        ))
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS generated_reports_api_insert ON public.generated_reports")
