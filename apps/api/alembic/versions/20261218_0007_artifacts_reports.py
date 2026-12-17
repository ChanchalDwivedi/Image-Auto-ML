"""Private model artifacts and report metadata with bounded retention."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0007"
down_revision = "20261218_0006"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "model_artifacts",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=False),
        sa.Column("format", sa.String(16), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("storage_path", sa.String(512), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("run_id", "architecture", "format", "version", name="artifact_run_arch_format_version_unique"),
        sa.CheckConstraint("status IN ('pending','processing','ready','failed','expired')", name="artifact_status_known"),
        sa.CheckConstraint("format IN ('pytorch','onnx','keras','tflite','zip')", name="artifact_format_known"),
        schema="public",
    )
    op.create_table(
        "generated_reports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=True),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="pending"),
        sa.Column("storage_path", sa.String(512), nullable=True),
        sa.Column("size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("checksum_sha256", sa.String(64), nullable=True),
        sa.Column("version", sa.String(64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("kind IN ('comparison','dataset','evaluation')", name="report_kind_known"),
        sa.CheckConstraint("status IN ('pending','processing','ready','failed','expired')", name="report_status_known"),
        schema="public",
    )
    for table in ("model_artifacts", "generated_reports"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated")
        op.execute(f"GRANT SELECT ON public.{table} TO authenticated, image_automl_api, image_automl_api_write")
        owner = "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = (SELECT auth.uid()))"
        api_owner = "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)"
        op.execute(f"CREATE POLICY {table}_owner_read ON public.{table} FOR SELECT TO authenticated USING ({owner})")
        op.execute(f"CREATE POLICY {table}_api_read ON public.{table} FOR SELECT TO image_automl_api USING ({api_owner})")
        op.execute(f"CREATE POLICY {table}_write_read ON public.{table} FOR SELECT TO image_automl_api_write USING ({api_owner})")
    op.execute("GRANT INSERT, UPDATE (status, storage_path, size_bytes, checksum_sha256, expires_at, error_message, updated_at) ON public.model_artifacts, public.generated_reports TO image_automl_api_write")


def downgrade() -> None:
    op.drop_table("generated_reports", schema="public")
    op.drop_table("model_artifacts", schema="public")
