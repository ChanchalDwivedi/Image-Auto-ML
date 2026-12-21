"""Push subscription ownership and append-only administrative audit records."""

from alembic import op
import sqlalchemy as sa

revision = "20261221_0020"
down_revision = "20261221_0019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "push_subscriptions",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("endpoint", sa.String(2048), nullable=False),
        sa.Column("p256dh", sa.String(256), nullable=False),
        sa.Column("auth", sa.String(256), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["user_id"], ["auth.users.id"], ondelete="CASCADE"),
        sa.UniqueConstraint("user_id", "endpoint", name="push_subscriptions_user_endpoint_unique"),
        schema="public",
    )
    op.create_index("push_subscriptions_user_idx", "push_subscriptions", ["user_id"], schema="public")
    op.execute("ALTER TABLE public.push_subscriptions ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.push_subscriptions FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT, INSERT, UPDATE, DELETE ON public.push_subscriptions TO image_automl_api_write")
    op.execute("""
        CREATE POLICY push_subscriptions_owner_all ON public.push_subscriptions
        FOR ALL TO image_automl_api_write
        USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)
        WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)
    """)

    op.create_table(
        "admin_audit_events",
        sa.Column("id", sa.UUID(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("actor_user_id", sa.UUID(), nullable=False),
        sa.Column("action", sa.String(120), nullable=False),
        sa.Column("resource_type", sa.String(80), nullable=False),
        sa.Column("resource_id", sa.String(160), nullable=True),
        sa.Column("metadata", sa.dialects.postgresql.JSONB(), nullable=False, server_default=sa.text("'{}'::jsonb")),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.ForeignKeyConstraint(["actor_user_id"], ["auth.users.id"], ondelete="RESTRICT"),
        schema="public",
    )
    op.create_index("admin_audit_events_actor_time_idx", "admin_audit_events", ["actor_user_id", "created_at"], schema="public")
    op.execute("ALTER TABLE public.admin_audit_events ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.admin_audit_events FROM PUBLIC, anon, authenticated")
    op.execute("GRANT INSERT ON public.admin_audit_events TO image_automl_api_write")
    op.execute("""
        CREATE POLICY admin_audit_events_insert_owner ON public.admin_audit_events
        FOR INSERT TO image_automl_api_write
        WITH CHECK (actor_user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)
    """)
    # Keep the existing admin authorization boundary and record successful
    # overview reads inside the already-authorized SECURITY DEFINER function.
    op.execute("""
        CREATE OR REPLACE FUNCTION public.admin_overview_counts()
        RETURNS TABLE(user_count bigint, project_count bigint, job_count bigint, notification_count bigint)
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE subject_id uuid;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN;
            END IF;
            INSERT INTO public.admin_audit_events (actor_user_id, action, resource_type, metadata)
            VALUES (subject_id, 'admin_overview.read', 'admin_overview', '{}'::jsonb);
            RETURN QUERY SELECT
                (SELECT count(*) FROM public.profiles),
                (SELECT count(*) FROM public.projects WHERE deleted_at IS NULL),
                (SELECT count(*) FROM public.processing_jobs),
                (SELECT count(*) FROM public.notifications);
        END;
        $$
    """)


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS admin_audit_events_insert_owner ON public.admin_audit_events")
    op.drop_table("admin_audit_events", schema="public")
    op.execute("DROP POLICY IF EXISTS push_subscriptions_owner_all ON public.push_subscriptions")
    op.drop_table("push_subscriptions", schema="public")
