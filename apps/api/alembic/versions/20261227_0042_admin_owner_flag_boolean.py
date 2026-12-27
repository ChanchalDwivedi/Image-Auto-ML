"""Keep the admin directory Owner marker boolean when no owner is configured."""

from alembic import op


revision = "20261227_0042"
down_revision = "20261227_0041"
branch_labels = None
depends_on = None


def _replace_admin_users_list(owner_expression: str) -> None:
    op.execute(f"""
        CREATE OR REPLACE FUNCTION public.admin_users_list(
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
                       r.role, p.created_at, {owner_expression} AS is_owner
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


def upgrade() -> None:
    # SQL equality against a NULL owner ID returns NULL; the API schema requires
    # a boolean so an unconfigured owner cannot break the entire directory read.
    _replace_admin_users_list("coalesce(p.id = p_owner_id AND r.role = 'admin', false)")


def downgrade() -> None:
    _replace_admin_users_list("(p.id = p_owner_id AND r.role = 'admin')")
