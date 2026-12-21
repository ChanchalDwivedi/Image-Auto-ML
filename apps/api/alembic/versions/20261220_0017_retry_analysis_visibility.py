"""Permit verified owner retry admission to read preserved analysis and classes.

The write role's draft-only INSERT/UPDATE/DELETE policies remain unchanged.
"""

from alembic import op

revision = "20261220_0017"
down_revision = "20261218_0016"
branch_labels = None
depends_on = None


def upgrade() -> None:
    owner = "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"
    visible = ("EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id "
               f"AND p.owner_id = {owner} AND p.deleted_at IS NULL "
               "AND p.status IN ('draft', 'failed', 'cancelled'))")
    op.execute("DROP POLICY IF EXISTS classes_api_write_read ON public.project_classes")
    op.execute(f"CREATE POLICY classes_api_write_read ON public.project_classes FOR SELECT TO image_automl_api_write USING ({visible})")
    op.execute("DROP POLICY IF EXISTS analysis_api_write_read ON public.project_analyses")
    op.execute(f"CREATE POLICY analysis_api_write_read ON public.project_analyses FOR SELECT TO image_automl_api_write USING ({visible})")


def downgrade() -> None:
    owner = "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"
    draft = ("EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id "
             f"AND p.owner_id = {owner} AND p.status = 'draft')")
    op.execute("DROP POLICY IF EXISTS classes_api_write_read ON public.project_classes")
    op.execute(f"CREATE POLICY classes_api_write_read ON public.project_classes FOR SELECT TO image_automl_api_write USING ({draft})")
    op.execute("DROP POLICY IF EXISTS analysis_api_write_read ON public.project_analyses")
    op.execute(f"CREATE POLICY analysis_api_write_read ON public.project_analyses FOR SELECT TO image_automl_api_write USING ({draft})")
