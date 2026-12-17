"""Versioned project drafts and validated AI analyses.

Revision ID: 20261215_0003
Revises: 20261214_0002
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261215_0003"
down_revision = "20261214_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("project_classes", sa.Column("position", sa.Integer(), nullable=True), schema="public")
    op.execute("""
        WITH ordered AS (
          SELECT id, row_number() OVER (PARTITION BY project_id ORDER BY created_at, id) - 1 AS n
          FROM public.project_classes
        )
        UPDATE public.project_classes c SET position = ordered.n FROM ordered WHERE c.id = ordered.id
    """)
    op.alter_column("project_classes", "position", nullable=False, server_default="0", schema="public")
    op.create_check_constraint("classes_position_nonnegative", "project_classes", "position >= 0", schema="public")
    op.create_unique_constraint("classes_project_position_unique", "project_classes", ["project_id", "position"], schema="public")
    op.add_column("projects", sa.Column("input_version", sa.Integer(), nullable=False, server_default="1"), schema="public")
    op.add_column("projects", sa.Column("revision", sa.Integer(), nullable=False, server_default="1"), schema="public")
    op.add_column("projects", sa.Column("analysis_requested_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column("projects", sa.Column("selected_architectures", postgresql.ARRAY(sa.Text()), nullable=False, server_default="{}"), schema="public")
    op.create_check_constraint("projects_input_version_positive", "projects", "input_version >= 1", schema="public")
    op.create_check_constraint("projects_revision_positive", "projects", "revision >= 1", schema="public")
    op.create_check_constraint("projects_architecture_count", "projects", "cardinality(selected_architectures) <= 5", schema="public")
    op.create_check_constraint(
        "projects_architecture_known", "projects",
        "selected_architectures <@ ARRAY['ResNet50','EfficientNetV2-S','MobileNetV3-Large','ConvNeXt-Tiny','ViT-B/16']::text[]",
        schema="public",
    )
    op.create_table(
        "project_analyses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("input_version", sa.Integer(), nullable=False),
        sa.Column("fingerprint", sa.String(64), nullable=False),
        sa.Column("model", sa.String(80), nullable=False),
        sa.Column("result", postgresql.JSONB(), nullable=False),
        sa.Column("confirmed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("project_id", "input_version", name="analysis_project_version_unique"),
        sa.CheckConstraint("input_version >= 1", name="analysis_version_positive"),
        sa.CheckConstraint("fingerprint ~ '^[0-9a-f]{64}$'", name="analysis_fingerprint_hex"),
        schema="public",
    )
    op.create_index("analysis_project_created_idx", "project_analyses", ["project_id", "created_at"], schema="public")
    op.execute("ALTER TABLE public.project_analyses ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.project_analyses FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.project_analyses TO authenticated, image_automl_api")
    op.execute("CREATE POLICY analysis_owner_read ON public.project_analyses FOR SELECT TO authenticated USING (EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = (SELECT auth.uid())))")
    op.execute("CREATE POLICY analysis_api_read ON public.project_analyses FOR SELECT TO image_automl_api USING (EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid))")

    # Only the verified-subject API write role may change drafts. It has no
    # permission to update status or execute processing/worker transitions.
    op.execute("GRANT SELECT ON public.projects, public.project_classes, public.project_analyses TO image_automl_api_write")
    op.execute("GRANT INSERT (id, owner_id, name) ON public.projects TO image_automl_api_write")
    op.execute("GRANT UPDATE (name, input_version, revision, selected_architectures, analysis_requested_at, updated_at) ON public.projects TO image_automl_api_write")
    op.execute("GRANT INSERT (project_id, name, description, position) ON public.project_classes TO image_automl_api_write")
    op.execute("GRANT UPDATE (name, description, position) ON public.project_classes TO image_automl_api_write")
    op.execute("GRANT DELETE ON public.project_classes TO image_automl_api_write")
    op.execute("GRANT INSERT (project_id, input_version, fingerprint, model, result) ON public.project_analyses TO image_automl_api_write")
    op.execute("GRANT UPDATE (confirmed_at) ON public.project_analyses TO image_automl_api_write")

    op.execute("CREATE POLICY projects_api_write_read ON public.projects FOR SELECT TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY projects_api_write_insert ON public.projects FOR INSERT TO image_automl_api_write WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND status = 'draft')")
    op.execute("CREATE POLICY projects_api_write_update ON public.projects FOR UPDATE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND status = 'draft') WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND status = 'draft')")
    owner_check = "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND p.status = 'draft')"
    op.execute(f"CREATE POLICY classes_api_write_read ON public.project_classes FOR SELECT TO image_automl_api_write USING ({owner_check})")
    op.execute(f"CREATE POLICY classes_api_write_insert ON public.project_classes FOR INSERT TO image_automl_api_write WITH CHECK ({owner_check})")
    op.execute(f"CREATE POLICY classes_api_write_update ON public.project_classes FOR UPDATE TO image_automl_api_write USING ({owner_check}) WITH CHECK ({owner_check})")
    op.execute(f"CREATE POLICY classes_api_write_delete ON public.project_classes FOR DELETE TO image_automl_api_write USING ({owner_check})")
    op.execute(f"CREATE POLICY analysis_api_write_read ON public.project_analyses FOR SELECT TO image_automl_api_write USING ({owner_check})")
    op.execute(f"CREATE POLICY analysis_api_write_insert ON public.project_analyses FOR INSERT TO image_automl_api_write WITH CHECK ({owner_check})")
    op.execute(f"CREATE POLICY analysis_api_write_update ON public.project_analyses FOR UPDATE TO image_automl_api_write USING ({owner_check}) WITH CHECK ({owner_check})")


def downgrade() -> None:
    op.drop_table("project_analyses", schema="public")
    op.drop_constraint("classes_project_position_unique", "project_classes", schema="public", type_="unique")
    op.drop_constraint("classes_position_nonnegative", "project_classes", schema="public", type_="check")
    op.drop_column("project_classes", "position", schema="public")
    op.drop_constraint("projects_architecture_known", "projects", schema="public", type_="check")
    op.drop_constraint("projects_architecture_count", "projects", schema="public", type_="check")
    op.drop_constraint("projects_input_version_positive", "projects", schema="public", type_="check")
    op.drop_constraint("projects_revision_positive", "projects", schema="public", type_="check")
    op.drop_column("projects", "selected_architectures", schema="public")
    op.drop_column("projects", "input_version", schema="public")
    op.drop_column("projects", "revision", schema="public")
    op.drop_column("projects", "analysis_requested_at", schema="public")
