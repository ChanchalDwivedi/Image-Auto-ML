"""Give workers a write-only event sequence without event-table read access."""

from alembic import op

revision = "20261218_0014"
down_revision = "20261218_0013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SEQUENCE IF NOT EXISTS public.processing_event_sequence AS bigint")
    op.execute("""
        SELECT setval(
            'public.processing_event_sequence',
            COALESCE((SELECT max(sequence) FROM public.processing_events), 0) + 1,
            false
        )
    """)
    op.execute("GRANT USAGE, SELECT ON SEQUENCE public.processing_event_sequence TO image_automl_worker")


def downgrade() -> None:
    op.execute("REVOKE ALL ON SEQUENCE public.processing_event_sequence FROM image_automl_worker")
    op.execute("DROP SEQUENCE IF EXISTS public.processing_event_sequence")
