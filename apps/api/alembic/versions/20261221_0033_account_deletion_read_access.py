"""Allow the read-only API role to inspect deletion state for idempotency."""

from alembic import op


revision = "20261221_0033"
down_revision = "20261221_0032"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON TABLE public.account_deletions TO image_automl_api")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON TABLE public.account_deletions FROM image_automl_api")
