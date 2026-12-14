"""Create Supabase-linked profiles and roles with owner-only RLS.

Revision ID: 20261214_0001
Revises:
"""

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "20261214_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Supabase Auth owns auth.users; this migration never alters its schema.
    op.create_table(
        "profiles",
        sa.Column("id", postgresql.UUID(as_uuid=True), sa.ForeignKey("auth.users.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("full_name", sa.Text(), nullable=False, server_default=""),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("char_length(full_name) <= 200", name="profiles_full_name_length"),
        schema="public",
    )
    op.create_table(
        "user_roles",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("public.profiles.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("role", sa.String(16), nullable=False, server_default="user"),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.text("now()")),
        sa.CheckConstraint("role IN ('user', 'admin')", name="user_roles_known_role"),
        schema="public",
    )
    op.execute("CREATE INDEX user_roles_role_idx ON public.user_roles (role)")
    op.execute("ALTER TABLE public.profiles ENABLE ROW LEVEL SECURITY")
    op.execute("ALTER TABLE public.user_roles ENABLE ROW LEVEL SECURITY")

    # The API login receives membership in this no-login role outside migration,
    # with its password stored only in the owner's secret manager.
    op.execute("DO $$ BEGIN IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'image_automl_api') THEN CREATE ROLE image_automl_api NOLOGIN; END IF; END $$")
    op.execute("REVOKE ALL ON public.profiles, public.user_roles FROM PUBLIC, anon, authenticated")
    op.execute("GRANT USAGE ON SCHEMA public TO authenticated, image_automl_api")
    op.execute("GRANT SELECT ON public.profiles, public.user_roles TO authenticated, image_automl_api")

    op.execute("CREATE POLICY profiles_owner_read ON public.profiles FOR SELECT TO authenticated USING ((SELECT auth.uid()) = id)")
    op.execute("CREATE POLICY roles_owner_read ON public.user_roles FOR SELECT TO authenticated USING ((SELECT auth.uid()) = user_id)")
    op.execute("CREATE POLICY profiles_api_read ON public.profiles FOR SELECT TO image_automl_api USING (id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")
    op.execute("CREATE POLICY roles_api_read ON public.user_roles FOR SELECT TO image_automl_api USING (user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid)")

    op.execute("""
        CREATE FUNCTION public.handle_new_auth_user() RETURNS trigger
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        BEGIN
            INSERT INTO public.profiles (id, full_name)
            VALUES (
                NEW.id,
                left(btrim(coalesce(NEW.raw_user_meta_data->>'full_name', NEW.raw_user_meta_data->>'name', '')), 200)
            )
            ON CONFLICT (id) DO NOTHING;
            INSERT INTO public.user_roles (user_id, role)
            VALUES (NEW.id, 'user')
            ON CONFLICT (user_id) DO NOTHING;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.handle_new_auth_user() FROM PUBLIC")
    op.execute("CREATE TRIGGER on_auth_user_created AFTER INSERT ON auth.users FOR EACH ROW EXECUTE FUNCTION public.handle_new_auth_user()")

    # Existing Auth users receive the same minimum profile without role changes.
    op.execute("""
        INSERT INTO public.profiles (id, full_name)
        SELECT id, left(btrim(coalesce(raw_user_meta_data->>'full_name', raw_user_meta_data->>'name', '')), 200)
        FROM auth.users ON CONFLICT (id) DO NOTHING
    """)
    op.execute("INSERT INTO public.user_roles (user_id, role) SELECT id, 'user' FROM public.profiles ON CONFLICT (user_id) DO NOTHING")


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS on_auth_user_created ON auth.users")
    op.execute("DROP FUNCTION IF EXISTS public.handle_new_auth_user()")
    op.drop_table("user_roles", schema="public")
    op.drop_table("profiles", schema="public")
