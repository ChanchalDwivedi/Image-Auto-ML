"""Initial owner-scoped projects, classes, and appearance preferences.

Revision ID: 20261214_0002
Revises: 20261214_0001
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261214_0002"
down_revision = "20261214_0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "projects",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="draft"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("char_length(btrim(name)) BETWEEN 1 AND 200", name="projects_name_length"),
        sa.CheckConstraint("status IN ('draft','queued','processing','completed','partially_completed','failed','cancelled')", name="projects_status_known"),
        schema="public",
    )
    op.create_index("projects_owner_created_idx", "projects", ["owner_id", "created_at"], schema="public")
    op.create_index("projects_owner_status_idx", "projects", ["owner_id", "status"], schema="public")
    op.create_table(
        "project_classes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("name", sa.Text(), nullable=False),
        sa.Column("description", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("char_length(btrim(name)) BETWEEN 1 AND 100", name="classes_name_length"),
        sa.CheckConstraint("char_length(description) <= 2000", name="classes_description_length"),
        schema="public",
    )
    op.create_index("classes_project_idx", "project_classes", ["project_id"], schema="public")
    op.execute("CREATE UNIQUE INDEX classes_project_name_idx ON public.project_classes (project_id, lower(name))")
    op.create_table(
        "user_preferences",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("theme", sa.String(8), nullable=False, server_default="system"),
        sa.Column("sidebar_collapsed", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("reduced_motion", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("theme IN ('light','dark','system')", name="preferences_theme_known"),
        schema="public",
    )

    for table in ("projects", "project_classes", "user_preferences"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.projects, public.project_classes, public.user_preferences TO authenticated, image_automl_api")
    op.execute("CREATE POLICY projects_owner_read ON public.projects FOR SELECT TO authenticated USING (owner_id = (SELECT auth.uid()))")
    op.execute("CREATE POLICY projects_api_read ON public.projects FOR SELECT TO image_automl_api USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY classes_owner_read ON public.project_classes FOR SELECT TO authenticated USING (EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = (SELECT auth.uid())))")
    op.execute("CREATE POLICY classes_api_read ON public.project_classes FOR SELECT TO image_automl_api USING (EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid))")
    op.execute("CREATE POLICY preferences_owner_read ON public.user_preferences FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()))")
    op.execute("CREATE POLICY preferences_api_read ON public.user_preferences FOR SELECT TO image_automl_api USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")

    # The runtime login may assume this role only for bounded profile/preference edits.
    # It receives no writes on project state, roles, or Auth-owned tables.
    op.execute("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'image_automl_api_write') THEN CREATE ROLE image_automl_api_write NOLOGIN; END IF; END $$")
    op.execute("GRANT USAGE ON SCHEMA public TO image_automl_api_write")
    op.execute("GRANT SELECT (id, full_name, created_at, updated_at) ON public.profiles TO image_automl_api_write")
    op.execute("GRANT UPDATE (full_name, updated_at) ON public.profiles TO image_automl_api_write")
    op.execute("GRANT SELECT, INSERT, UPDATE (theme, sidebar_collapsed, reduced_motion, updated_at) ON public.user_preferences TO image_automl_api_write")
    op.execute("CREATE POLICY profiles_api_write_read ON public.profiles FOR SELECT TO image_automl_api_write USING (id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY profiles_api_write_update ON public.profiles FOR UPDATE TO image_automl_api_write USING (id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid) WITH CHECK (id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY preferences_api_write_read ON public.user_preferences FOR SELECT TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY preferences_api_write_insert ON public.user_preferences FOR INSERT TO image_automl_api_write WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY preferences_api_write_update ON public.user_preferences FOR UPDATE TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid) WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")


def downgrade() -> None:
    op.drop_table("user_preferences", schema="public")
    op.drop_table("project_classes", schema="public")
    op.drop_table("projects", schema="public")
