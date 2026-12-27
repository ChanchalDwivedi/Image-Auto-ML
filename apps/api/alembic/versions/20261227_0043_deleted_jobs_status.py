"""Expose deleted-project jobs with an admin-only Deleted status."""

from alembic import op

revision = "20261227_0043"
down_revision = "20261227_0042"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE OR REPLACE FUNCTION public.admin_module_data(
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


def downgrade() -> None:
    op.execute("""
CREATE OR REPLACE FUNCTION public.admin_module_data(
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
                IF p_status IS NOT NULL AND p_status NOT IN ('queued','processing','completed','partially_completed','failed','cancelled') THEN
                    RETURN jsonb_build_object('status', 'invalid_filter');
                END IF;
                SELECT count(*) INTO total_count FROM public.processing_jobs j
                JOIN public.projects p ON p.id = j.project_id
                JOIN public.profiles pr ON pr.id = p.owner_id
                JOIN auth.users u ON u.id = p.owner_id
                WHERE (p_status IS NULL OR j.status = p_status)
                  AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0);
                SELECT coalesce(jsonb_agg(to_jsonb(rows) ORDER BY rows.created_at DESC, rows.job_id), '[]'::jsonb)
                INTO items FROM (
                    SELECT j.id AS job_id, j.project_id, p.name AS project_name, p.owner_id,
                           pr.full_name AS owner_name, coalesce(u.email,'') AS owner_email,
                           j.status, j.stage, j.attempt, j.completed_count, j.total_count,
                           j.created_at, j.updated_at, j.started_at, j.finished_at, j.error_code
                    FROM public.processing_jobs j
                    JOIN public.projects p ON p.id = j.project_id
                    JOIN public.profiles pr ON pr.id = p.owner_id
                    JOIN auth.users u ON u.id = p.owner_id
                    WHERE (p_status IS NULL OR j.status = p_status)
                      AND (search_value = '' OR strpos(lower(p.name || ' ' || coalesce(pr.full_name,'') || ' ' || coalesce(u.email,'')), lower(search_value)) > 0)
                    ORDER BY j.created_at DESC, j.id
                    LIMIT p_page_size OFFSET ((p_page - 1) * p_page_size)
                ) AS rows;
                SELECT coalesce(jsonb_object_agg(counts.status, counts.total), '{}'::jsonb) INTO status_counts
                FROM (
                    SELECT status, count(*) AS total FROM public.processing_jobs GROUP BY status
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
