"""Restrict administrator role changes to the configured owner."""

from alembic import op


revision = "20261228_0044"
down_revision = "20261227_0043"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Remove the only historical callable signature before creating a version
    # that takes no owner ID from its function caller.
    op.execute("REVOKE ALL ON FUNCTION public.admin_set_user_role(uuid, text, text, uuid) FROM PUBLIC, anon, authenticated, image_automl_api_write")
    op.execute("DROP FUNCTION public.admin_set_user_role(uuid, text, text, uuid)")
    op.execute("""
        CREATE OR REPLACE FUNCTION public.admin_set_user_role(
            p_user_id uuid, p_new_role text, p_confirmation text
        ) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            subject_id uuid;
            configured_owner_id uuid;
            owner_setting text;
            actor_role text;
            old_role text;
            admin_count bigint;
            expected_confirmation text;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL THEN
                RETURN jsonb_build_object('status', 'forbidden');
            END IF;

            -- Serialize changes before reading the owner/admin state so concurrent
            -- role mutations cannot bypass the existing last-admin protection.
            PERFORM pg_advisory_xact_lock(874239104);
            SELECT role INTO actor_role
            FROM public.user_roles
            WHERE user_id = subject_id
            FOR SHARE;
            IF actor_role IS DISTINCT FROM 'admin' THEN
                RETURN jsonb_build_object('status', 'forbidden');
            END IF;

            -- The backend sets this transaction-local value from server-only
            -- ADMIN_OWNER_USER_ID. It is not a function argument and cannot be
            -- supplied through the role-change request. The API database roles
            -- are not exposed to ordinary Supabase authenticated users.
            owner_setting := NULLIF(current_setting('app.admin_owner_user_id', true), '');
            IF owner_setting IS NULL OR owner_setting !~* '^[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$' THEN
                RETURN jsonb_build_object('status', 'owner_not_configured');
            END IF;
            configured_owner_id := owner_setting::uuid;
            IF NOT EXISTS (
                SELECT 1 FROM public.user_roles
                WHERE user_id = configured_owner_id AND role = 'admin'
            ) THEN
                RETURN jsonb_build_object('status', 'owner_not_configured');
            END IF;
            IF subject_id IS DISTINCT FROM configured_owner_id THEN
                RETURN jsonb_build_object('status', 'owner_required');
            END IF;

            IF p_new_role IS NULL OR p_new_role NOT IN ('user', 'admin') THEN
                RETURN jsonb_build_object('status', 'invalid_role');
            END IF;
            expected_confirmation := CASE WHEN p_new_role = 'admin' THEN 'MAKE ADMIN' ELSE 'REMOVE ADMIN' END;
            IF p_confirmation IS DISTINCT FROM expected_confirmation THEN
                RETURN jsonb_build_object('status', 'confirmation_required');
            END IF;
            IF p_user_id = subject_id THEN
                RETURN jsonb_build_object('status', 'self_change_blocked');
            END IF;
            IF p_user_id = configured_owner_id THEN
                RETURN jsonb_build_object('status', 'owner_protected');
            END IF;

            SELECT role INTO old_role
            FROM public.user_roles
            WHERE user_id = p_user_id
            FOR UPDATE;
            IF NOT FOUND THEN
                RETURN jsonb_build_object('status', 'target_not_found');
            END IF;
            IF old_role = p_new_role THEN
                RETURN jsonb_build_object('status', 'unchanged', 'role', old_role);
            END IF;
            IF old_role = 'admin' AND p_new_role = 'user' THEN
                SELECT count(*) INTO admin_count
                FROM public.user_roles
                WHERE role = 'admin';
                IF admin_count <= 1 THEN
                    RETURN jsonb_build_object('status', 'last_admin_protected');
                END IF;
            END IF;

            UPDATE public.user_roles SET role = p_new_role WHERE user_id = p_user_id;
            INSERT INTO public.admin_audit_events (actor_user_id, action, resource_type, resource_id, metadata)
            VALUES (
                subject_id,
                CASE WHEN p_new_role = 'admin' THEN 'admin.user.promoted' ELSE 'admin.user.demoted' END,
                'user_role',
                p_user_id::text,
                jsonb_build_object('previous_role', old_role, 'new_role', p_new_role)
            );
            RETURN jsonb_build_object('status', 'updated', 'role', p_new_role);
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_set_user_role(uuid, text, text) FROM PUBLIC, anon, authenticated, image_automl_api, image_automl_api_write")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_set_user_role(uuid, text, text) TO image_automl_api_write")


def downgrade() -> None:
    raise RuntimeError(
        "Refusing to restore peer-admin role delegation. Roll forward with a reviewed security fix instead."
    )
