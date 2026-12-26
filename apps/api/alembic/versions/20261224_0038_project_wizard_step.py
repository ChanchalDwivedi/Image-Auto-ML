"""Persist the current project wizard step for draft resume.

Revision ID: 20261224_0038
Revises: 20261222_0037
"""

from alembic import op
import sqlalchemy as sa


revision = "20261224_0038"
down_revision = "20261222_0037"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("wizard_step", sa.SmallInteger(), nullable=False, server_default="0"), schema="public")
    op.create_check_constraint("projects_wizard_step_valid", "projects", "wizard_step BETWEEN 0 AND 2", schema="public")
    op.execute("GRANT UPDATE (wizard_step) ON public.projects TO image_automl_api_write")


def downgrade() -> None:
    op.drop_constraint("projects_wizard_step_valid", "projects", schema="public", type_="check")
    op.drop_column("projects", "wizard_step", schema="public")
