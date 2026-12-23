"""Permit the scoped delete policy to inspect the account's role row."""

from alembic import op


revision = "20261221_0032"
down_revision = "20261221_0031"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON TABLE public.user_roles TO image_automl_api_write")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON TABLE public.user_roles FROM image_automl_api_write")
