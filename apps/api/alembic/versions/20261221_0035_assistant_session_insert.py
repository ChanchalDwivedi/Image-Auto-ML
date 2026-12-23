"""Allow the assistant to set the session expiry during scoped creation."""

from alembic import op


revision = "20261221_0035"
down_revision = "20261221_0034"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        "GRANT INSERT (owner_id, expires_at) ON TABLE public.chat_sessions "
        "TO image_automl_api_write"
    )


def downgrade() -> None:
    op.execute(
        "REVOKE INSERT (owner_id, expires_at) ON TABLE public.chat_sessions "
        "FROM image_automl_api_write"
    )
