"""Immutable evaluation results, class metrics, confusion data, and benchmarks."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0005"
down_revision = "20261218_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "evaluation_runs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.processing_jobs.id", ondelete="SET NULL"), nullable=True),
        sa.Column("dataset_id", sa.String(128), nullable=False),
        sa.Column("status", sa.String(24), nullable=False, server_default="running"),
        sa.Column("test_size", sa.Integer(), nullable=False),
        sa.Column("split_fingerprint", sa.String(128), nullable=False),
        sa.Column("preprocessing", postgresql.JSONB(), nullable=False),
        sa.Column("hardware", postgresql.JSONB(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("test_size >= 0", name="evaluation_test_size_nonnegative"),
        sa.CheckConstraint("status IN ('running','completed','partially_completed','failed')", name="evaluation_status_known"),
        schema="public",
    )
    op.create_index("evaluation_runs_project_created_idx", "evaluation_runs", ["project_id", "created_at"], schema="public")
    op.create_table(
        "evaluation_class_metrics",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=False),
        sa.Column("class_label", sa.String(100), nullable=False),
        sa.Column("support", sa.Integer(), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("precision", sa.Float(), nullable=True),
        sa.Column("recall", sa.Float(), nullable=True),
        sa.Column("f1", sa.Float(), nullable=True),
        sa.UniqueConstraint("run_id", "architecture", "class_label", name="evaluation_class_metric_unique"),
        schema="public",
    )
    op.create_table(
        "evaluation_benchmarks",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=False),
        sa.Column("accuracy", sa.Float(), nullable=True),
        sa.Column("macro_precision", sa.Float(), nullable=True),
        sa.Column("macro_recall", sa.Float(), nullable=True),
        sa.Column("macro_f1", sa.Float(), nullable=True),
        sa.Column("weighted_precision", sa.Float(), nullable=True),
        sa.Column("weighted_recall", sa.Float(), nullable=True),
        sa.Column("weighted_f1", sa.Float(), nullable=True),
        sa.Column("latency_ms_median", sa.Float(), nullable=True),
        sa.Column("end_to_end_latency_ms", sa.Float(), nullable=True),
        sa.Column("duration_seconds", sa.Float(), nullable=True),
        sa.Column("total_params", sa.BigInteger(), nullable=True),
        sa.Column("trainable_params", sa.BigInteger(), nullable=True),
        sa.Column("artifact_size_bytes", sa.BigInteger(), nullable=True),
        sa.Column("score", sa.Float(), nullable=True),
        sa.Column("benchmark_context", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("run_id", "architecture", name="evaluation_benchmark_unique"),
        schema="public",
    )
    op.create_table(
        "evaluation_confusion",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=False),
        sa.Column("matrix", postgresql.JSONB(), nullable=False),
        sa.Column("normalized_matrix", postgresql.JSONB(), nullable=True),
        sa.UniqueConstraint("run_id", "architecture", name="evaluation_confusion_unique"),
        schema="public",
    )
    op.create_table(
        "evaluation_recommendations",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(32), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=True),
        sa.Column("reason", sa.String(500), nullable=False),
        sa.Column("score", sa.Float(), nullable=True),
        schema="public",
    )
    for table in ("evaluation_runs", "evaluation_class_metrics", "evaluation_benchmarks", "evaluation_confusion", "evaluation_recommendations"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated")
        op.execute(f"GRANT SELECT ON public.{table} TO authenticated, image_automl_api, image_automl_api_write")
        owner = "EXISTS (SELECT 1 FROM public.projects p JOIN public.evaluation_runs r ON r.project_id = p.id WHERE r.id = run_id AND p.owner_id = (SELECT auth.uid()))" if table != "evaluation_runs" else "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = (SELECT auth.uid()))"
        api_owner = "EXISTS (SELECT 1 FROM public.projects p JOIN public.evaluation_runs r ON r.project_id = p.id WHERE r.id = run_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)" if table != "evaluation_runs" else "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)"
        op.execute(f"CREATE POLICY {table}_owner_read ON public.{table} FOR SELECT TO authenticated USING ({owner})")
        op.execute(f"CREATE POLICY {table}_api_read ON public.{table} FOR SELECT TO image_automl_api USING ({api_owner})")
        op.execute(f"CREATE POLICY {table}_write_read ON public.{table} FOR SELECT TO image_automl_api_write USING ({api_owner})")
    op.execute("GRANT INSERT ON public.evaluation_runs, public.evaluation_class_metrics, public.evaluation_benchmarks, public.evaluation_confusion, public.evaluation_recommendations TO image_automl_api_write")


def downgrade() -> None:
    for table in ("evaluation_recommendations", "evaluation_confusion", "evaluation_benchmarks", "evaluation_class_metrics", "evaluation_runs"):
        op.drop_table(table, schema="public")
