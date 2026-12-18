"""Lifecycle tombstones, expiry metadata, and immutable job input snapshots."""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261218_0009"
down_revision = "20261218_0008"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("projects", sa.Column("deleted_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column("projects", sa.Column("retention_expires_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.add_column("processing_jobs", sa.Column("input_snapshot", postgresql.JSONB(), nullable=True), schema="public")
    op.create_index("projects_deleted_expiry_idx", "projects", ["deleted_at", "retention_expires_at"], schema="public")
    op.execute("GRANT UPDATE (deleted_at, retention_expires_at) ON public.projects TO image_automl_api_write")
    # Column grants still prevent the API role from editing owner IDs or arbitrary data.
    op.execute("DROP POLICY projects_api_write_update ON public.projects")
    op.execute("CREATE POLICY projects_api_write_update ON public.projects FOR UPDATE TO image_automl_api_write USING (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid AND deleted_at IS NULL) WITH CHECK (owner_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    for policy, role, owner in (
        ("projects_owner_read", "authenticated", "(SELECT auth.uid())"),
        ("projects_api_read", "image_automl_api", "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"),
        ("projects_api_write_read", "image_automl_api_write", "NULLIF(current_setting('app.verified_user_id', true), '')::uuid"),
    ):
        op.execute(f"DROP POLICY {policy} ON public.projects")
        # PostgreSQL applies SELECT visibility to UPDATE's new row. The constrained
        # writer role must see its own tombstone to create it; UPDATE USING still
        # prevents any later mutation, and the normal read roles hide it.
        tombstone_filter = "" if role == "image_automl_api_write" else " AND deleted_at IS NULL"
        op.execute(f"CREATE POLICY {policy} ON public.projects FOR SELECT TO {role} USING (owner_id = {owner}{tombstone_filter})")
    op.execute("GRANT UPDATE (input_snapshot) ON public.processing_jobs TO image_automl_api_write")


def downgrade() -> None:
    op.drop_index("projects_deleted_expiry_idx", table_name="projects", schema="public")
    op.drop_column("processing_jobs", "input_snapshot", schema="public")
    op.drop_column("projects", "retention_expires_at", schema="public")
    op.drop_column("projects", "deleted_at", schema="public")
