"""Allow the scoped assistant writer to validate and return its own session."""

from alembic import op


revision = "20261221_0034"
down_revision = "20261221_0033"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # The existing RLS policy remains owner-scoped through app.verified_user_id.
    # SELECT is required for INSERT ... RETURNING and the session ownership check.
    op.execute(
        "GRANT SELECT (id, owner_id, expires_at) ON TABLE public.chat_sessions "
        "TO image_automl_api_write"
    )
    op.execute(
        "GRANT INSERT (owner_id, expires_at) ON TABLE public.chat_sessions "
        "TO image_automl_api_write"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE SELECT (id, owner_id, expires_at) ON TABLE public.chat_sessions "
        "FROM image_automl_api_write"
    )
    op.execute(
        "REVOKE INSERT (owner_id, expires_at) ON TABLE public.chat_sessions "
        "FROM image_automl_api_write"
    )
