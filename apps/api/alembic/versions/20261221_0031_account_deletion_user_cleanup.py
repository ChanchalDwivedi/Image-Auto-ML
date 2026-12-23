"""Allow the scoped API role to remove account-owned identity rows."""

from alembic import op


revision = "20261221_0031"
down_revision = "20261221_0030"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("GRANT SELECT ON TABLE public.user_roles TO image_automl_api_write")
    op.execute("GRANT DELETE ON TABLE public.user_roles TO image_automl_api_write")
    op.execute("GRANT DELETE ON TABLE public.profiles TO image_automl_api_write")


def downgrade() -> None:
    op.execute("REVOKE SELECT ON TABLE public.user_roles FROM image_automl_api_write")
    op.execute("REVOKE DELETE ON TABLE public.user_roles FROM image_automl_api_write")
    op.execute("REVOKE DELETE ON TABLE public.profiles FROM image_automl_api_write")
