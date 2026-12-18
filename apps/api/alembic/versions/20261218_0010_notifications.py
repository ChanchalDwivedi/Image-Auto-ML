"""Private in-app notification inbox; delivery channels remain unconfigured."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0010"
down_revision = "20261218_0009"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "notifications",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("body", sa.String(500), nullable=False),
        sa.Column("project_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.projects.id", ondelete="SET NULL"), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("read_at", sa.DateTime(timezone=True), nullable=True),
        sa.CheckConstraint("kind IN ('system','project','training','export')", name="notification_kind_known"),
        sa.CheckConstraint("char_length(btrim(title)) BETWEEN 1 AND 160", name="notification_title_length"),
        sa.CheckConstraint("char_length(body) BETWEEN 1 AND 500", name="notification_body_length"),
        schema="public",
    )
    op.create_index("notifications_user_created_idx", "notifications", ["user_id", "created_at", "id"], schema="public")
    op.create_index("notifications_user_unread_idx", "notifications", ["user_id", "created_at"], schema="public", postgresql_where=sa.text("read_at IS NULL"))
    op.execute("ALTER TABLE public.notifications ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.notifications FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.notifications TO image_automl_api, image_automl_api_write")
    op.execute("GRANT UPDATE (read_at) ON public.notifications TO image_automl_api_write")
    subject = "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"
    for role in ("image_automl_api", "image_automl_api_write"):
        op.execute(f"CREATE POLICY notifications_{role}_read ON public.notifications FOR SELECT TO {role} USING (user_id = {subject})")
    op.execute(f"CREATE POLICY notifications_api_mark_read ON public.notifications FOR UPDATE TO image_automl_api_write USING (user_id = {subject}) WITH CHECK (user_id = {subject})")
    # Runtime roles cannot forge inbox items. A future trusted producer needs its
    # own explicit grant and must enforce project ownership before inserting.


def downgrade() -> None:
    op.drop_table("notifications", schema="public")
