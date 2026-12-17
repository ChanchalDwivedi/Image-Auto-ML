"""Durable processing jobs and append-only events, owner scoped."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0004"
down_revision = "20261215_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "processing_jobs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("idempotency_key", sa.String(128), nullable=False),
        sa.Column("status", sa.String(24), nullable=False),
        sa.Column("stage", sa.String(80), nullable=False),
        sa.Column("completed_count", sa.Integer(), nullable=True),
        sa.Column("total_count", sa.Integer(), nullable=True),
        sa.Column("activity", sa.String(500), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("heartbeat_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_code", sa.String(80), nullable=True),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("project_id", "idempotency_key", name="processing_job_project_key_unique"),
        sa.CheckConstraint("status IN ('queued','processing','completed','partially_completed','failed','cancelled')", name="processing_job_status_known"),
        sa.CheckConstraint("attempt >= 0", name="processing_job_attempt_nonnegative"),
        schema="public",
    )
    op.create_index("processing_jobs_project_created_idx", "processing_jobs", ["project_id", "created_at"], schema="public")
    op.create_table(
        "processing_events",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="CASCADE"), nullable=False),
        sa.Column("job_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.processing_jobs.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.BigInteger(), nullable=False),
        sa.Column("event_type", sa.String(80), nullable=False),
        sa.Column("stage", sa.String(80), nullable=False),
        sa.Column("message", sa.String(500), nullable=False),
        sa.Column("payload", postgresql.JSONB(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.UniqueConstraint("job_id", "sequence", name="processing_event_job_sequence_unique"),
        schema="public",
    )
    op.create_index("processing_events_project_sequence_idx", "processing_events", ["project_id", "sequence"], schema="public")
    op.execute("ALTER TABLE public.processing_jobs ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.processing_events ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.processing_jobs, public.processing_events FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.processing_jobs, public.processing_events TO authenticated, image_automl_api")
    owner = "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = (SELECT auth.uid()))"
    api_owner = "EXISTS (SELECT 1 FROM public.projects p WHERE p.id = project_id AND p.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)"
    op.execute(f"CREATE POLICY processing_jobs_owner_read ON public.processing_jobs FOR SELECT TO authenticated USING ({owner})")
    op.execute(f"CREATE POLICY processing_events_owner_read ON public.processing_events FOR SELECT TO authenticated USING ({owner})")
    op.execute(f"CREATE POLICY processing_jobs_api_read ON public.processing_jobs FOR SELECT TO image_automl_api USING ({api_owner})")
    op.execute(f"CREATE POLICY processing_events_api_read ON public.processing_events FOR SELECT TO image_automl_api USING ({api_owner})")
    op.execute("GRANT SELECT, INSERT, UPDATE (status, stage, completed_count, total_count, activity, started_at, finished_at, heartbeat_at, attempt, error_code, error_message, updated_at) ON public.processing_jobs TO image_automl_api_write")
    op.execute("GRANT SELECT, INSERT ON public.processing_events TO image_automl_api_write")
    op.execute(f"CREATE POLICY processing_jobs_api_write ON public.processing_jobs FOR ALL TO image_automl_api_write USING ({api_owner}) WITH CHECK ({api_owner})")
    op.execute(f"CREATE POLICY processing_events_api_write ON public.processing_events FOR INSERT TO image_automl_api_write WITH CHECK ({api_owner})")
    op.execute("GRANT UPDATE (status, updated_at) ON public.projects TO image_automl_api_write")


def downgrade() -> None:
    op.drop_table("processing_events", schema="public")
    op.drop_table("processing_jobs", schema="public")
