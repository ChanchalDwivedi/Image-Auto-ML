"""Store versioned, purpose specific external assistant consent."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision = "20261228_0048"
down_revision = "20261228_0047"
branch_labels = None
depends_on = None

def upgrade() -> None:
    op.create_table(
        "privacy_consents",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("purpose", sa.String(64), primary_key=True),
        sa.Column("granted", sa.Boolean(), nullable=False, server_default=sa.text("false")),
        sa.Column("policy_version", sa.String(32), nullable=False),
        sa.Column("consented_at", sa.DateTime(timezone=True)),
        sa.Column("withdrawn_at", sa.DateTime(timezone=True)),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("purpose = 'assistant_external_processing'", name="privacy_consents_known_purpose"),
        sa.CheckConstraint("(granted AND consented_at IS NOT NULL AND withdrawn_at IS NULL) OR (NOT granted AND withdrawn_at IS NOT NULL)", name="privacy_consents_state_valid"),
        schema="public",
    )
    op.execute("ALTER TABLE public.privacy_consents ENABLE ROW LEVEL SECURITY")
    op.execute("REVOKE ALL ON public.privacy_consents FROM PUBLIC, anon, authenticated")
    op.execute("GRANT SELECT ON public.privacy_consents TO image_automl_api")
    op.execute("GRANT SELECT, INSERT, UPDATE ON public.privacy_consents TO image_automl_api_write")
    op.execute("CREATE POLICY privacy_consents_api_read ON public.privacy_consents FOR SELECT TO image_automl_api USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY privacy_consents_api_write_read ON public.privacy_consents FOR SELECT TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY privacy_consents_api_write_insert ON public.privacy_consents FOR INSERT TO image_automl_api_write WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY privacy_consents_api_write_update ON public.privacy_consents FOR UPDATE TO image_automl_api_write USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid) WITH CHECK (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")

def downgrade() -> None:
    op.drop_table("privacy_consents", schema="public")
