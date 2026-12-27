"""Add narrowly scoped, audited admin user lookup and role changes."""

from alembic import op


revision = "20261227_0040"
down_revision = "20261224_0039"
branch_labels = None
depends_on = None


def upgrade() -> None:
    # Admin APIs get no table-wide user or role grants. SECURITY DEFINER functions
    # enforce the verified actor and audit each successful directory/role action.
    op.execute("""
        CREATE FUNCTION public.admin_users_list(
            p_owner_id uuid, p_search text, p_role text, p_page integer, p_page_size integer
        ) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            subject_id uuid;
            search_value text;
            total_count bigint;
            page_users jsonb;
            owner_is_admin boolean;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles
                WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN NULL;
            END IF;
            IF p_page IS NULL OR p_page < 1 OR p_page_size IS NULL OR p_page_size < 1 OR p_page_size > 100
               OR (p_role IS NOT NULL AND p_role NOT IN ('user', 'admin')) THEN
                RETURN jsonb_build_object('status', 'invalid_request');
            END IF;
            search_value := left(btrim(coalesce(p_search, '')), 100);

            SELECT count(*) INTO total_count
            FROM public.profiles AS p
            JOIN auth.users AS u ON u.id = p.id
            JOIN public.user_roles AS r ON r.user_id = p.id
            WHERE (p_role IS NULL OR r.role = p_role)
              AND (search_value = '' OR strpos(
                  lower(coalesce(p.full_name, '') || ' ' || coalesce(u.email, '')),
                  lower(search_value)
              ) > 0);

            SELECT coalesce(jsonb_agg(jsonb_build_object(
                'user_id', listed.user_id,
                'full_name', listed.full_name,
                'email', listed.email,
                'role', listed.role,
                'created_at', listed.created_at,
                'is_owner', listed.is_owner
            ) ORDER BY lower(coalesce(nullif(listed.full_name, ''), listed.email)), listed.user_id), '[]'::jsonb)
            INTO page_users
            FROM (
                SELECT p.id AS user_id, p.full_name, coalesce(u.email, '') AS email,
                       r.role, p.created_at, (p.id = p_owner_id AND r.role = 'admin') AS is_owner
                FROM public.profiles AS p
                JOIN auth.users AS u ON u.id = p.id
                JOIN public.user_roles AS r ON r.user_id = p.id
                WHERE (p_role IS NULL OR r.role = p_role)
                  AND (search_value = '' OR strpos(
                      lower(coalesce(p.full_name, '') || ' ' || coalesce(u.email, '')),
                      lower(search_value)
                  ) > 0)
                ORDER BY lower(coalesce(nullif(p.full_name, ''), u.email, '')), p.id
                LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
            ) AS listed;

            INSERT INTO public.admin_audit_events (actor_user_id, action, resource_type, metadata)
            VALUES (subject_id, 'admin.users.read', 'user_directory',
                    jsonb_build_object('page', p_page, 'page_size', p_page_size, 'search_used', search_value <> ''));

            SELECT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = p_owner_id AND role = 'admin'
            ) INTO owner_is_admin;
            RETURN jsonb_build_object(
                'users', page_users,
                'total', total_count,
                'page', p_page,
                'page_size', p_page_size,
                'owner_configured', owner_is_admin,
                'viewer_user_id', subject_id
            );
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_users_list(uuid, text, text, integer, integer) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_users_list(uuid, text, text, integer, integer) TO image_automl_api")

    op.execute("""
        CREATE FUNCTION public.admin_set_user_role(
            p_user_id uuid, p_new_role text, p_confirmation text, p_owner_id uuid
        ) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            subject_id uuid;
            actor_role text;
            old_role text;
            admin_count bigint;
            expected_confirmation text;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL THEN
                RETURN jsonb_build_object('status', 'forbidden');
            END IF;
            -- Serialize role changes so two concurrent demotions cannot each
            -- observe multiple admins and leave the platform without one.
            PERFORM pg_advisory_xact_lock(874239104);
            SELECT role INTO actor_role FROM public.user_roles
            WHERE user_id = subject_id FOR SHARE;
            IF actor_role IS DISTINCT FROM 'admin' THEN
                RETURN jsonb_build_object('status', 'forbidden');
            END IF;
            IF p_owner_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles
                WHERE user_id = p_owner_id AND role = 'admin'
            ) THEN
                RETURN jsonb_build_object('status', 'owner_not_configured');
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
            IF p_owner_id IS NOT NULL AND p_user_id = p_owner_id THEN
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
                FROM public.user_roles WHERE role = 'admin';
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
    op.execute("REVOKE ALL ON FUNCTION public.admin_set_user_role(uuid, text, text, uuid) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_set_user_role(uuid, text, text, uuid) TO image_automl_api_write")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.admin_set_user_role(uuid, text, text, uuid)")
    op.execute("DROP FUNCTION IF EXISTS public.admin_users_list(uuid, text, text, integer, integer)")
