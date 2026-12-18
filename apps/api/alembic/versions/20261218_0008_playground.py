"""Private prediction metadata and owner-bound feedback; no uploaded image bytes."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0008"
down_revision = "20261218_0007"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "predictions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("run_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.evaluation_runs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("architecture", sa.String(80), nullable=False),
        sa.Column("predicted_class", sa.String(100), nullable=False),
        sa.Column("scores", postgresql.JSONB(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        schema="public",
    )
    op.create_index("predictions_user_created_idx", "predictions", ["user_id", "created_at"], schema="public")
    op.create_table(
        "prediction_feedback",
        sa.Column("prediction_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.predictions.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rating", sa.SmallInteger(), nullable=False),
        sa.Column("verdict", sa.String(12), nullable=False),
        sa.Column("comment", sa.String(1000), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("rating BETWEEN 1 AND 5", name="prediction_feedback_rating_bounds"),
        sa.CheckConstraint("verdict IN ('correct','incorrect','not_sure')", name="prediction_feedback_verdict_known"),
        schema="public",
    )
    for table in ("predictions", "prediction_feedback"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated")
        op.execute(f"GRANT SELECT ON public.{table} TO authenticated, image_automl_api, image_automl_api_write")
        op.execute(f"CREATE POLICY {table}_owner_read ON public.{table} FOR SELECT TO authenticated USING (user_id = (SELECT auth.uid()))")
        for role in ("image_automl_api", "image_automl_api_write"):
            op.execute(f"CREATE POLICY {table}_{role}_read ON public.{table} FOR SELECT TO {role} USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("GRANT INSERT (user_id, project_id, run_id, architecture, predicted_class, scores) ON public.predictions TO image_automl_api_write")
    op.execute("GRANT INSERT (prediction_id, user_id, rating, verdict, comment), UPDATE (rating, verdict, comment, updated_at) ON public.prediction_feedback TO image_automl_api_write")
    op.execute("CREATE POLICY predictions_api_write_insert ON public.predictions FOR INSERT TO image_automl_api_write WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = user_id) AND EXISTS (SELECT 1 FROM public.evaluation_runs r WHERE r.id = run_id AND r.project_id = project_id))")
    owner = "user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND EXISTS (SELECT 1 FROM public.predictions p WHERE p.id = prediction_id AND p.user_id = user_id)"
    op.execute(f"CREATE POLICY feedback_api_write_insert ON public.prediction_feedback FOR INSERT TO image_automl_api_write WITH CHECK ({owner})")
    op.execute(f"CREATE POLICY feedback_api_write_update ON public.prediction_feedback FOR UPDATE TO image_automl_api_write USING ({owner}) WITH CHECK ({owner})")


def downgrade() -> None:
    op.drop_table("prediction_feedback", schema="public")
    op.drop_table("predictions", schema="public")
