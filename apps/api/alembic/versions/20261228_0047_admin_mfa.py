"""Require a verified TOTP and AAL2 for administrator application data."""

from alembic import op

revision = "20261228_0047"
down_revision = "20261228_0046"
branch_labels = None
depends_on = None


_AUTHENTICATED_DATA_TABLES = (
    "profiles",
    "user_roles",
    "projects",
    "project_classes",
    "user_preferences",
    "project_analyses",
    "processing_jobs",
    "processing_events",
    "evaluation_runs",
    "evaluation_class_metrics",
    "evaluation_benchmarks",
    "evaluation_confusion",
    "evaluation_recommendations",
    "model_artifacts",
    "generated_reports",
    "predictions",
    "prediction_feedback",
    "chat_sessions",
    "chat_messages",
)


def upgrade() -> None:
    # Used by the trusted API role. The user ID must match the transaction's
    # identity context, so an API caller cannot query another account's factor.
    op.execute("GRANT USAGE ON SCHEMA private TO image_automl_api, image_automl_api_write")
    op.execute("""
        CREATE FUNCTION private.user_has_verified_totp(p_user_id uuid)
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = ''
        AS $$
            SELECT COALESCE(
                p_user_id = NULLIF(current_setting('app.verified_user_id', true), '')::uuid
                AND EXISTS (
                    SELECT 1
                    FROM auth.mfa_factors AS f
                    WHERE f.user_id = p_user_id
                      AND f.factor_type = 'totp'
                      AND f.status = 'verified'
                ),
                false
            )
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION private.user_has_verified_totp(uuid) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION private.user_has_verified_totp(uuid) TO image_automl_api, image_automl_api_write")

    # Security-definer avoids recursive evaluation of user_roles' own RLS
    # policy. It exposes only a boolean for the caller's own Supabase subject.
    op.execute("""
        CREATE FUNCTION public.current_user_admin_mfa_access_allowed()
        RETURNS boolean
        LANGUAGE sql
        STABLE
        SECURITY DEFINER
        SET search_path = ''
        AS $$
            SELECT NOT EXISTS (
                SELECT 1
                FROM public.user_roles AS r
                WHERE r.user_id = auth.uid()
                  AND r.role = 'admin'
            ) OR (
                (auth.jwt() ->> 'aal') = 'aal2'
                AND EXISTS (
                    SELECT 1
                    FROM auth.mfa_factors AS f
                    WHERE f.user_id = auth.uid()
                      AND f.factor_type = 'totp'
                      AND f.status = 'verified'
                )
            )
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.current_user_admin_mfa_access_allowed() FROM PUBLIC, anon")
    op.execute("GRANT EXECUTE ON FUNCTION public.current_user_admin_mfa_access_allowed() TO authenticated")

    # Restrictive policies compose with every existing owner policy: regular
    # users retain their current access, while admin accounts require both AAL2
    # and a currently verified TOTP even on direct Supabase Data API requests.
    for table in _AUTHENTICATED_DATA_TABLES:
        op.execute(f"""
            CREATE POLICY {table}_admin_mfa_required
            ON public.{table}
            AS RESTRICTIVE
            FOR ALL
            TO authenticated
            USING (public.current_user_admin_mfa_access_allowed())
            WITH CHECK (public.current_user_admin_mfa_access_allowed())
        """)


def downgrade() -> None:
    for table in reversed(_AUTHENTICATED_DATA_TABLES):
        op.execute(f"DROP POLICY IF EXISTS {table}_admin_mfa_required ON public.{table}")
    op.execute("DROP FUNCTION IF EXISTS public.current_user_admin_mfa_access_allowed()")
    op.execute("DROP FUNCTION IF EXISTS private.user_has_verified_totp(uuid)")
