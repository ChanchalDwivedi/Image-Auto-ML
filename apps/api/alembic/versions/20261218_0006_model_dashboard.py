"""Additional immutable metadata needed by the model dashboard."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0006"
down_revision = "20261218_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("evaluation_runs", sa.Column("dataset_stats", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("evaluation_runs", sa.Column("training_history", postgresql.JSONB(), nullable=False, server_default="[]"), schema="public")
    op.add_column("evaluation_runs", sa.Column("best_epoch", sa.Integer(), nullable=True), schema="public")
    op.add_column("evaluation_runs", sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("class_map", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("preprocess", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("config", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("versions", postgresql.JSONB(), nullable=False, server_default="{}"), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("artifact_available", sa.Boolean(), nullable=False, server_default=sa.text("false")), schema="public")
    op.add_column("evaluation_benchmarks", sa.Column("artifact_checksum", sa.String(64), nullable=True), schema="public")
    op.add_column("evaluation_confusion", sa.Column("labels", postgresql.JSONB(), nullable=False, server_default="[]"), schema="public")


def downgrade() -> None:
    for column, table in (("labels", "evaluation_confusion"), ("artifact_checksum", "evaluation_benchmarks"), ("artifact_available", "evaluation_benchmarks"), ("versions", "evaluation_benchmarks"), ("config", "evaluation_benchmarks"), ("preprocess", "evaluation_benchmarks"), ("class_map", "evaluation_benchmarks"), ("retention_expires_at", "evaluation_runs"), ("best_epoch", "evaluation_runs"), ("training_history", "evaluation_runs"), ("dataset_stats", "evaluation_runs")):
        op.drop_column(column, table, schema="public")
