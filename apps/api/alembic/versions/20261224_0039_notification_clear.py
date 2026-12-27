"""Allow verified owners to clear their own notification inbox."""

from alembic import op

revision = "20261224_0039"
down_revision = "20261224_0038"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT DELETE ON public.notifications TO image_automl_api_write")
    subject = "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"
    op.execute(
        "CREATE POLICY notifications_api_clear ON public.notifications "
        f"FOR DELETE TO image_automl_api_write USING (user_id = {subject})"
    )


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS notifications_api_clear ON public.notifications")
    op.execute("REVOKE DELETE ON public.notifications FROM image_automl_api_write")
