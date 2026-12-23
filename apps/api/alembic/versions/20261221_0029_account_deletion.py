"""Durable account deletion state and owner-scoped cleanup permissions."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261221_0029"
down_revision = "20261221_0028"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "account_deletions",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False, unique=True),
        sa.Column("status", sa.String(32), nullable=False, server_default="processing"),
        sa.Column("attempt", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("error_message", sa.String(500), nullable=True),
        sa.Column("requested_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("status IN ('processing','auth_deletion_pending','complete')", name="account_deletion_status_known"),
        schema="public",
    )
    op.execute("ALTER TABLE public.account_deletions ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.account_deletions FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT, INSERT, UPDATE (status, attempt, error_message, completed_at, updated_at) ON public.account_deletions TO image_automl_api_write")
    op.execute("CREATE POLICY account_deletions_api_read ON public.account_deletions FOR SELECT TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY account_deletions_api_insert ON public.account_deletions FOR INSERT TO image_automl_api_write WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY account_deletions_api_update ON public.account_deletions FOR UPDATE TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid) WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")

    op.execute("GRANT DELETE ON public.projects, public.notifications, public.push_subscriptions, public.user_preferences, public.predictions, public.chat_sessions, public.user_roles, public.profiles TO image_automl_api_write")
    op.execute("CREATE POLICY projects_api_write_delete ON public.projects FOR DELETE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY projects_api_write_tombstone ON public.projects FOR UPDATE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND deleted_at IS NULL) WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND deleted_at IS NOT NULL)")
    for table, column in (("notifications", "user_id"), ("push_subscriptions", "user_id"),
                          ("user_preferences", "user_id"), ("predictions", "user_id"),
                          ("chat_sessions", "owner_id"), ("user_roles", "user_id"), ("profiles", "id")):
        if table == "chat_sessions":
            continue
        op.execute(f"CREATE POLICY {table}_api_write_delete ON public.{table} FOR DELETE TO image_automl_api_write USING ({column} = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")


def downgrade() -> None:
    for table in ("profiles", "user_roles", "chat_sessions", "predictions", "user_preferences", "push_subscriptions", "notifications", "projects"):
        if table == "chat_sessions":
            continue
        op.execute(f"DROP POLICY IF EXISTS {table}_api_write_delete ON public.{table}")
    op.execute("DROP POLICY IF EXISTS projects_api_write_tombstone ON public.projects")
    op.execute("DROP POLICY IF EXISTS account_deletions_api_update ON public.account_deletions")
    op.execute("DROP POLICY IF EXISTS account_deletions_api_insert ON public.account_deletions")
    op.execute("DROP POLICY IF EXISTS account_deletions_api_read ON public.account_deletions")
    op.drop_table("account_deletions", schema="public")
