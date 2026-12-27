"""Add audited admin project, queue, analytics, feedback, and audit services."""

from alembic import op
import sqlalchemy as sa


revision = "20261227_0041"
down_revision = "20261227_0040"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("prediction_feedback", sa.Column("admin_status", sa.String(16), nullable=False, server_default="open"), schema="public")
    op.add_column("prediction_feedback", sa.Column("admin_category", sa.String(24), nullable=False, server_default="general"), schema="public")
    op.add_column("prediction_feedback", sa.Column("admin_note", sa.String(1000), nullable=False, server_default=""), schema="public")
    op.add_column("prediction_feedback", sa.Column("reviewed_by", sa.UUID(), nullable=True), schema="public")
    op.add_column("prediction_feedback", sa.Column("reviewed_at", sa.DateTime(timezone=True), nullable=True), schema="public")
    op.create_foreign_key("prediction_feedback_reviewer_fk", "prediction_feedback", "profiles", ["reviewed_by"], ["id"], source_schema="public", referent_schema="public", ondelete="SET NULL")
    op.create_check_constraint("prediction_feedback_admin_status_known", "prediction_feedback", "admin_status IN ('open','triaged','resolved')", schema="public")
    op.create_check_constraint("prediction_feedback_admin_category_known", "prediction_feedback", "admin_category IN ('general','bug','model','dataset','account','other')", schema="public")
    op.create_index("prediction_feedback_admin_queue_idx", "prediction_feedback", ["admin_status", "created_at"], schema="public")

    op.execute("""
        CREATE FUNCTION public.admin_module_data(
            p_module text, p_search text, p_status text, p_page integer, p_page_size integer
        ) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            subject_id uuid;
            search_value text;
            total_count bigint;
            items jsonb;
            status_counts jsonb;
            summary jsonb;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN NULL;
            END IF;
            IF p_module IS NULL OR p_module NOT IN ('projects','jobs','analytics','feedback','logs')
               OR p_page IS NULL OR p_page < 1 OR p_page_size IS NULL OR p_page_size < 1 OR p_page_size > 100 THEN
                RETURN jsonb_build_object('status', 'invalid_request');
            END IF;
            search_value := left(btrim(coalesce(p_search, '')), 100);

            IF p_module = 'projects' THEN
                IF p_status IS NOT NULL AND p_status NOT IN ('draft','queued','processing','completed','partially_completed','failed','cancelled') THEN
                    RETURN jsonb_build_object('status', 'invalid_filter');
                END IF;
                SELECT count(*) INTO total_count FROM public.projects AS p
                JOIN public.profiles AS pr ON pr.id = p.owner_id
                JOIN auth.users AS u ON u.id = p.owner_id
                WHERE p.deleted_at IS NULL
                  AND (p_status IS NULL OR p.status = p_status)
                  AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0);
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.updated_at DESC, rows.project_id), '[]'::jsonb)
                INTO items FROM (
                    SELECT p.id AS project_id, p.name, p.status, p.created_at, p.updated_at,
                           p.owner_id, pr.full_name AS owner_name, coalesce(u.email, '') AS owner_email,
                           (SELECT count(*) FROM public.processing_jobs j WHERE j.project_id = p.id) AS job_count,
                           ((SELECT coalesce(sum(a.size_bytes), 0) FROM public.model_artifacts a WHERE a.project_id = p.id AND a.status = 'ready') +
                            (SELECT coalesce(sum(g.size_bytes), 0) FROM public.generated_reports g WHERE g.project_id = p.id AND g.status = 'ready'))::bigint AS storage_bytes
                    FROM public.projects AS p
                    JOIN public.profiles AS pr ON pr.id = p.owner_id
                    JOIN auth.users AS u ON u.id = p.owner_id
                    WHERE p.deleted_at IS NULL
                      AND (p_status IS NULL OR p.status = p_status)
                      AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0)
                    ORDER BY p.updated_at DESC, p.id
                    LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
                ) AS rows;
                SELECT coalesce(jsonb_object_agg(counts.status, counts.total), '{}'::jsonb) INTO status_counts
                FROM (SELECT p.status, count(*) AS total FROM public.projects p WHERE p.deleted_at IS NULL GROUP BY p.status) counts;
                INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
                VALUES(subject_id, 'admin.projects.read', 'projects', jsonb_build_object('page',p_page,'page_size',p_page_size,'search_used',search_value <> ''));
                RETURN jsonb_build_object('items',items,'total',total_count,'page',p_page,'page_size',p_page_size,'status_counts',status_counts);
            ELSIF p_module = 'jobs' THEN
                IF p_status IS NOT NULL AND p_status NOT IN ('queued','processing','completed','partially_completed','failed','cancelled','deleted') THEN
                    RETURN jsonb_build_object('status', 'invalid_filter');
                END IF;
                SELECT count(*) INTO total_count FROM public.processing_jobs j
                JOIN public.projects p ON p.id = j.project_id
                JOIN public.profiles pr ON pr.id = p.owner_id
                JOIN auth.users u ON u.id = p.owner_id
                WHERE (p_status IS NULL OR (CASE WHEN p.deleted_at IS NOT NULL THEN 'deleted' ELSE j.status END) = p_status)
                  AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0);
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.created_at DESC, rows.job_id), '[]'::jsonb)
                INTO items FROM (
                    SELECT j.id AS job_id, j.project_id, p.name AS project_name, p.owner_id,
                           pr.full_name AS owner_name, coalesce(u.email,'') AS owner_email,
                           CASE WHEN p.deleted_at IS NOT NULL THEN 'deleted' ELSE j.status END AS status,
                           (p.deleted_at IS NOT NULL) AS project_deleted,
                           j.stage, j.attempt, j.completed_count, j.total_count,
                           j.created_at, j.updated_at, j.started_at, j.finished_at, j.error_code
                    FROM public.processing_jobs j
                    JOIN public.projects p ON p.id = j.project_id
                    JOIN public.profiles pr ON pr.id = p.owner_id
                    JOIN auth.users u ON u.id = p.owner_id
                    WHERE (p_status IS NULL OR (CASE WHEN p.deleted_at IS NOT NULL THEN 'deleted' ELSE j.status END) = p_status)
                      AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0)
                    ORDER BY j.created_at DESC, j.id
                    LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
                ) AS rows;
                SELECT coalesce(jsonb_object_agg(counts.status, counts.total), '{}'::jsonb) INTO status_counts
                FROM (
                    SELECT CASE WHEN p.deleted_at IS NOT NULL THEN 'deleted' ELSE j.status END AS status, count(*) AS total
                    FROM public.processing_jobs j JOIN public.projects p ON p.id = j.project_id
                    GROUP BY CASE WHEN p.deleted_at IS NOT NULL THEN 'deleted' ELSE j.status END
                ) counts;
                INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
                VALUES(subject_id, 'admin.jobs.read', 'processing_jobs', jsonb_build_object('page',p_page,'page_size',p_page_size,'search_used',search_value <> ''));
                RETURN jsonb_build_object('items',items,'total',total_count,'page',p_page,'page_size',p_page_size,'status_counts',status_counts);
            ELSIF p_module = 'analytics' THEN
                SELECT jsonb_build_object(
                    'run_count', count(*),
                    'completed_count', count(*) FILTER (WHERE status = 'completed'),
                    'partial_count', count(*) FILTER (WHERE status = 'partially_completed'),
                    'failed_count', count(*) FILTER (WHERE status = 'failed'),
                    'success_rate', CASE WHEN count(*) = 0 THEN NULL ELSE round((count(*) FILTER (WHERE status = 'completed') * 100.0 / count(*))::numeric, 1) END,
                    'benchmark_count', (SELECT count(*) FROM public.evaluation_benchmarks),
                    'average_macro_f1', (SELECT round(avg(macro_f1)::numeric, 4) FROM public.evaluation_benchmarks WHERE macro_f1 IS NOT NULL)
                ) INTO summary FROM public.evaluation_runs;
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.architecture), '[]'::jsonb) INTO items
                FROM (
                    SELECT b.architecture, count(*) AS evaluated_runs,
                           round(avg(b.macro_f1)::numeric,4) AS average_macro_f1,
                           round(avg(b.latency_ms_median)::numeric,2) AS average_latency_ms,
                           round(avg(b.artifact_size_bytes)::numeric,0) AS average_artifact_bytes
                    FROM public.evaluation_benchmarks b
                    GROUP BY b.architecture
                ) AS rows;
                INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
                VALUES(subject_id, 'admin.analytics.read', 'evaluation_runs', '{}'::jsonb);
                RETURN jsonb_build_object('summary',summary,'architectures',items);
            ELSIF p_module = 'feedback' THEN
                IF p_status IS NOT NULL AND p_status NOT IN ('open','triaged','resolved') THEN
                    RETURN jsonb_build_object('status', 'invalid_filter');
                END IF;
                SELECT count(*) INTO total_count FROM public.prediction_feedback f
                JOIN public.predictions pr ON pr.id = f.prediction_id
                JOIN public.projects p ON p.id = pr.project_id
                JOIN public.profiles owner_profile ON owner_profile.id = f.user_id
                JOIN auth.users u ON u.id = f.user_id
                WHERE (p_status IS NULL OR f.admin_status = p_status)
                  AND (search_value = '' OR strpos(lower(coalesce(pr.project_id::text,'') || ' ' || coalesce(p.name,'') || ' ' || coalesce(owner_profile.full_name,'') || ' ' || coalesce(u.email,'') || ' ' || coalesce(f.comment,'')), lower(search_value)) > 0);
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.created_at DESC, rows.feedback_id), '[]'::jsonb)
                INTO items FROM (
                    SELECT f.prediction_id AS feedback_id, f.user_id, owner_profile.full_name AS user_name,
                           coalesce(u.email,'') AS user_email, p.id AS project_id, p.name AS project_name,
                           pr.architecture, pr.predicted_class, f.rating, f.verdict, f.comment,
                           f.admin_status AS status, f.admin_category AS category, f.admin_note,
                           f.created_at, f.reviewed_at, f.reviewed_by
                    FROM public.prediction_feedback f
                    JOIN public.predictions pr ON pr.id = f.prediction_id
                    JOIN public.projects p ON p.id = pr.project_id
                    JOIN public.profiles owner_profile ON owner_profile.id = f.user_id
                    JOIN auth.users u ON u.id = f.user_id
                    WHERE (p_status IS NULL OR f.admin_status = p_status)
                      AND (search_value = '' OR strpos(lower(coalesce(pr.project_id::text,'') || ' ' || coalesce(p.name,'') || ' ' || coalesce(owner_profile.full_name,'') || ' ' || coalesce(u.email,'') || ' ' || coalesce(f.comment,'')), lower(search_value)) > 0)
                    ORDER BY f.created_at DESC, f.prediction_id
                    LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
                ) AS rows;
                SELECT coalesce(jsonb_object_agg(counts.admin_status, counts.total), '{}'::jsonb) INTO status_counts
                FROM (SELECT admin_status, count(*) AS total FROM public.prediction_feedback GROUP BY admin_status) counts;
                INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
                VALUES(subject_id, 'admin.feedback.read', 'prediction_feedback', jsonb_build_object('page',p_page,'page_size',p_page_size,'search_used',search_value <> ''));
                RETURN jsonb_build_object('items',items,'total',total_count,'page',p_page,'page_size',p_page_size,'status_counts',status_counts);
            ELSE
                IF p_status IS NOT NULL THEN RETURN jsonb_build_object('status', 'invalid_filter'); END IF;
                SELECT count(*) INTO total_count FROM public.admin_audit_events e
                LEFT JOIN public.profiles actor ON actor.id = e.actor_user_id
                WHERE search_value = '' OR strpos(lower(coalesce(e.action,'') || ' ' || coalesce(e.resource_type,'') || ' ' || coalesce(e.resource_id,'') || ' ' || coalesce(actor.full_name,'')), lower(search_value)) > 0;
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.created_at DESC, rows.event_id), '[]'::jsonb)
                INTO items FROM (
                    SELECT e.id AS event_id, e.actor_user_id, coalesce(actor.full_name,'') AS actor_name,
                           e.action, e.resource_type, e.resource_id, e.metadata, e.created_at
                    FROM public.admin_audit_events e
                    LEFT JOIN public.profiles actor ON actor.id = e.actor_user_id
                    WHERE search_value = '' OR strpos(lower(coalesce(e.action,'') || ' ' || coalesce(e.resource_type,'') || ' ' || coalesce(e.resource_id,'') || ' ' || coalesce(actor.full_name,'')), lower(search_value)) > 0
                    ORDER BY e.created_at DESC, e.id
                    LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
                ) AS rows;
                INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
                VALUES(subject_id, 'admin.audit.read', 'admin_audit_events', jsonb_build_object('page',p_page,'page_size',p_page_size,'search_used',search_value <> ''));
                RETURN jsonb_build_object('items',items,'total',total_count,'page',p_page,'page_size',p_page_size);
            END IF;
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_module_data(text, text, text, integer, integer) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_module_data(text, text, text, integer, integer) TO image_automl_api")

    op.execute("""
        CREATE FUNCTION public.admin_runtime_module_read(p_module text, p_owner_id uuid) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE subject_id uuid; owner_is_admin boolean;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN RETURN NULL; END IF;
            IF p_module IS NULL OR p_module NOT IN ('resources','providers','settings') THEN
                RETURN jsonb_build_object('status','invalid_module');
            END IF;
            INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, metadata)
            VALUES(subject_id, 'admin.' || p_module || '.read', p_module, '{}'::jsonb);
            SELECT EXISTS(SELECT 1 FROM public.user_roles WHERE user_id = p_owner_id AND role = 'admin')
            INTO owner_is_admin;
            RETURN jsonb_build_object('module',p_module,'owner_configured',owner_is_admin);
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_runtime_module_read(text, uuid) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_runtime_module_read(text, uuid) TO image_automl_api")

    op.execute("""
        CREATE FUNCTION public.admin_update_feedback(
            p_feedback_id uuid, p_status text, p_category text, p_admin_note text
        ) RETURNS jsonb
        LANGUAGE plpgsql SECURITY DEFINER SET search_path = '' AS $$
        DECLARE
            subject_id uuid;
            old_status text;
            old_category text;
        BEGIN
            subject_id := NULLIF(current_setting('app.verified_user_id', true), '')::uuid;
            IF subject_id IS NULL OR NOT EXISTS (
                SELECT 1 FROM public.user_roles WHERE user_id = subject_id AND role = 'admin'
            ) THEN
                RETURN jsonb_build_object('status','forbidden');
            END IF;
            IF p_status IS NULL OR p_status NOT IN ('open','triaged','resolved')
               OR p_category IS NULL OR p_category NOT IN ('general','bug','model','dataset','account','other')
               OR length(coalesce(p_admin_note,'')) > 1000 THEN
                RETURN jsonb_build_object('status','invalid_request');
            END IF;
            SELECT admin_status, admin_category INTO old_status, old_category
            FROM public.prediction_feedback WHERE prediction_id = p_feedback_id FOR UPDATE;
            IF NOT FOUND THEN RETURN jsonb_build_object('status','not_found'); END IF;
            UPDATE public.prediction_feedback SET admin_status = p_status, admin_category = p_category,
                admin_note = coalesce(p_admin_note,''), reviewed_by = subject_id, reviewed_at = now()
            WHERE prediction_id = p_feedback_id;
            INSERT INTO public.admin_audit_events(actor_user_id, action, resource_type, resource_id, metadata)
            VALUES(subject_id, 'admin.feedback.updated', 'prediction_feedback', p_feedback_id::text,
                   jsonb_build_object('previous_status',old_status,'status',p_status,'previous_category',old_category,'category',p_category));
            RETURN jsonb_build_object('status','updated','feedback_id',p_feedback_id,'admin_status',p_status,'admin_category',p_category);
        END;
        $$
    """)
    op.execute("REVOKE ALL ON FUNCTION public.admin_update_feedback(uuid, text, text, text) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION public.admin_update_feedback(uuid, text, text, text) TO image_automl_api_write")


def downgrade() -> None:
    op.execute("DROP FUNCTION IF EXISTS public.admin_update_feedback(uuid, text, text, text)")
    op.execute("DROP FUNCTION IF EXISTS public.admin_runtime_module_read(text, uuid)")
    op.execute("DROP FUNCTION IF EXISTS public.admin_module_data(text, text, text, integer, integer)")
    op.drop_index("prediction_feedback_admin_queue_idx", table_name="prediction_feedback", schema="public")
    op.drop_constraint("prediction_feedback_admin_category_known", "prediction_feedback", schema="public", type_="check")
    op.drop_constraint("prediction_feedback_admin_status_known", "prediction_feedback", schema="public", type_="check")
    op.drop_constraint("prediction_feedback_reviewer_fk", "prediction_feedback", schema="public", type_="foreignkey")
    op.drop_column("prediction_feedback", "reviewed_at", schema="public")
    op.drop_column("prediction_feedback", "reviewed_by", schema="public")
    op.drop_column("prediction_feedback", "admin_note", schema="public")
    op.drop_column("prediction_feedback", "admin_category", schema="public")
    op.drop_column("prediction_feedback", "admin_status", schema="public")
