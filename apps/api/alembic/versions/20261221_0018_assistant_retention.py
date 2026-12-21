"""Owner-scoped assistant conversations with seven-day retention."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261221_0018"
down_revision = "20261220_0017"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "knowledge_documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("title", sa.String(120), nullable=False),
        sa.Column("body", sa.String(12000), nullable=False),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("search_vector", postgresql.TSVECTOR(), sa.Computed("to_tsvector('english'::regconfig, title || ' ' || body)", persisted=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        schema="public",
    )
    op.create_index("knowledge_documents_search_idx", "knowledge_documents", ["search_vector"], schema="public", postgresql_using="gin")
    op.create_table(
        "api_usage",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("feature", sa.String(32), nullable=False),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        schema="public",
    )
    op.create_index("api_usage_owner_feature_time_idx", "api_usage", ["owner_id", "feature", "requested_at"], schema="public")
    op.create_table(
        "chat_sessions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("owner_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now() + interval '7 days'")),
        schema="public",
    )
    op.create_index("chat_sessions_owner_expiry_idx", "chat_sessions", ["owner_id", "expires_at"], schema="public")
    op.create_table(
        "chat_messages",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("session_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.chat_sessions.id", ondelete="CASCADE"), nullable=False),
        sa.Column("role", sa.String(12), nullable=False),
        sa.Column("content", sa.String(2000), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("role IN ('user','assistant')", name="chat_message_role_known"),
        schema="public",
    )
    op.create_index("chat_messages_session_created_idx", "chat_messages", ["session_id", "created_at"], schema="public")
    for table in ("chat_sessions", "chat_messages"):
        op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
        op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC, anon, authenticated")
        op.execute(f"GRANT SELECT ON public.{table} TO authenticated, image_automl_api, image_automl_api_write")
    op.execute("ALTER TABLE public.knowledge_documents ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.knowledge_documents FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.knowledge_documents TO image_automl_api")
    op.execute("CREATE POLICY knowledge_documents_api_read ON public.knowledge_documents FOR SELECT TO image_automl_api USING (published = true)")
    op.execute("ALTER TABLE public.api_usage ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.api_usage FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT, INSERT (owner_id, feature) ON public.api_usage TO image_automl_api_write")
    op.execute("CREATE POLICY api_usage_api_read ON public.api_usage FOR SELECT TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY api_usage_api_insert ON public.api_usage FOR INSERT TO image_automl_api_write WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY chat_sessions_owner_read ON public.chat_sessions FOR SELECT TO authenticated USING (owner_id = (SELECT auth.uid()) AND expires_at > now())")
    op.execute("CREATE POLICY chat_sessions_api_read ON public.chat_sessions FOR SELECT TO image_automl_api, image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND expires_at > now())")
    op.execute("CREATE POLICY chat_messages_owner_read ON public.chat_messages FOR SELECT TO authenticated USING (EXISTS (SELECT 1 FROM public.chat_sessions s WHERE s.id = session_id AND s.owner_id = (SELECT auth.uid()) AND s.expires_at > now()))")
    op.execute("CREATE POLICY chat_messages_api_read ON public.chat_messages FOR SELECT TO image_automl_api, image_automl_api_write USING (EXISTS (SELECT 1 FROM public.chat_sessions s WHERE s.id = session_id AND s.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND s.expires_at > now()))")
    op.execute("GRANT INSERT (owner_id), UPDATE (expires_at) ON public.chat_sessions TO image_automl_api_write")
    op.execute("GRANT INSERT (session_id, role, content) ON public.chat_messages TO image_automl_api_write")
    op.execute("CREATE POLICY chat_sessions_api_write_insert ON public.chat_sessions FOR INSERT TO image_automl_api_write WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY chat_sessions_api_write_update ON public.chat_sessions FOR UPDATE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid) WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY chat_sessions_api_write_delete ON public.chat_sessions FOR DELETE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("GRANT DELETE ON public.chat_sessions TO image_automl_api_write")
    op.execute("CREATE POLICY chat_messages_api_write_insert ON public.chat_messages FOR INSERT TO image_automl_api_write WITH CHECK (EXISTS (SELECT 1 FROM public.chat_sessions s WHERE s.id = session_id AND s.owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND s.expires_at > now()))")
    # The dedicated non-login worker may perform only expiration cleanup. It
    # cannot read active chat, active jobs, or unexpired artifacts.
    op.execute("CREATE POLICY chat_sessions_worker_cleanup ON public.chat_sessions FOR DELETE TO image_automl_worker USING (expires_at <= now())")
    op.execute("GRANT DELETE ON public.chat_sessions TO image_automl_worker")
    op.execute("CREATE POLICY artifacts_worker_expiry_read ON public.model_artifacts FOR SELECT TO image_automl_worker USING (status = 'ready' AND expires_at IS NOT NULL AND expires_at <= now())")
    op.execute("CREATE POLICY artifacts_worker_expiry_update ON public.model_artifacts FOR UPDATE TO image_automl_worker USING (status = 'ready' AND expires_at IS NOT NULL AND expires_at <= now()) WITH CHECK (status = 'expired' AND storage_path IS NULL)")
    op.execute("GRANT SELECT, UPDATE (status, storage_path, updated_at) ON public.model_artifacts TO image_automl_worker")
    op.execute("CREATE POLICY jobs_worker_retention_read ON public.processing_jobs FOR SELECT TO image_automl_worker USING (status IN ('completed','partially_completed','failed','cancelled') AND finished_at IS NOT NULL AND finished_at <= now() - interval '7 days')")
    op.execute("GRANT SELECT (project_id, status, finished_at) ON public.processing_jobs TO image_automl_worker")
    op.execute("CREATE POLICY projects_worker_tombstone_read ON public.projects FOR SELECT TO image_automl_worker USING (deleted_at IS NOT NULL)")
    op.execute("GRANT SELECT (id, deleted_at) ON public.projects TO image_automl_worker")


def downgrade() -> None:
    for policy, table in (("projects_worker_tombstone_read", "projects"), ("jobs_worker_retention_read", "processing_jobs"), ("artifacts_worker_expiry_update", "model_artifacts"), ("artifacts_worker_expiry_read", "model_artifacts"), ("chat_sessions_worker_cleanup", "chat_sessions")):
        op.execute(f"DROP POLICY IF EXISTS {policy} ON public.{table}")
    op.drop_table("chat_messages", schema="public")
    op.drop_table("chat_sessions", schema="public")
    op.drop_table("api_usage", schema="public")
    op.drop_table("knowledge_documents", schema="public")
