"""Allow only the account-deletion path to tombstone active projects."""

from alembic import op


revision = "20261221_0030"
down_revision = "20261221_0029"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Revision 20261221_0029 already creates this exact owner-scoped policy.
    # Keeping the duplicate CREATE here makes a fresh upgrade fail with
    # DuplicateObject before later revisions can be applied.
    pass


def downgrade() -> None:
    op.execute("DROP POLICY IF EXISTS projects_api_write_tombstone ON public.projects")
