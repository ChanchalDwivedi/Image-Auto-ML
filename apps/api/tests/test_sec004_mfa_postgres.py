"""Real PostgreSQL tests for SEC-004's conditional admin MFA RLS boundary."""

import os
from uuid import UUID, uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


ADMIN = UUID("11111111-1111-4111-8111-111111111111")
REGULAR = UUID("22222222-2222-4222-8222-222222222222")


def engine():
    url = os.environ["TEST_DATABASE_ADMIN_URL"]
    parsed = make_url(url)
    assert parsed.host in {"127.0.0.1", "localhost"}
    assert parsed.database == "sec009_test"
    return create_engine(url, pool_size=4, max_overflow=0)


def owned_project_count(db, user_id: UUID, aal: str | None) -> int:
    with db.begin() as connection:
        connection.execute(text("SET LOCAL ROLE authenticated"))
        connection.execute(text("SELECT set_config('request.jwt.claim.sub', :uid, true)"), {"uid": str(user_id)})
        connection.execute(text("SELECT set_config('request.jwt.claim.aal', :aal, true)"), {"aal": aal or ""})
        return connection.execute(text("SELECT count(*) FROM public.projects WHERE owner_id = :uid"), {"uid": user_id}).scalar_one()


def test_admin_aal1_is_blocked_and_regular_user_aal1_is_preserved():
    db = engine()
    admin_project, regular_project = uuid4(), uuid4()
    try:
        with db.begin() as connection:
            connection.execute(text("UPDATE public.user_roles SET role='admin' WHERE user_id=:uid"), {"uid": ADMIN})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id,:owner,'SEC004 admin project','draft')"), {"id": admin_project, "owner": ADMIN})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id,:owner,'SEC004 user project','draft')"), {"id": regular_project, "owner": REGULAR})
        assert owned_project_count(db, ADMIN, "aal1") == 0
        assert owned_project_count(db, REGULAR, "aal1") == 1
    finally:
        with db.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id IN (:admin,:regular)"), {"admin": admin_project, "regular": regular_project})
            connection.execute(text("UPDATE public.user_roles SET role='user' WHERE user_id=:uid"), {"uid": ADMIN})
        db.dispose()


def test_admin_aal2_requires_current_verified_totp_and_promotion_is_immediate():
    db = engine()
    project_id, factor_id = uuid4(), uuid4()
    try:
        with db.begin() as connection:
            connection.execute(text("UPDATE public.user_roles SET role='admin' WHERE user_id=:uid"), {"uid": ADMIN})
            connection.execute(text("INSERT INTO public.projects (id, owner_id, name, status) VALUES (:id,:owner,'SEC004 protected project','draft')"), {"id": project_id, "owner": ADMIN})
            connection.execute(text("INSERT INTO auth.mfa_factors (id,user_id,factor_type,status) VALUES (:id,:uid,'totp','verified')"), {"id": factor_id, "uid": ADMIN})
        assert owned_project_count(db, ADMIN, "aal2") == 1
        with db.begin() as connection:
            connection.execute(text("DELETE FROM auth.mfa_factors WHERE id=:id"), {"id": factor_id})
        # A stale AAL2 JWT cannot retain access after the final factor is gone.
        assert owned_project_count(db, ADMIN, "aal2") == 0

        # Promotion takes effect against the current user_roles value even when
        # the already-issued session still carries only AAL1.
        with db.begin() as connection:
            connection.execute(text("UPDATE public.user_roles SET role='admin' WHERE user_id=:uid"), {"uid": REGULAR})
        assert owned_project_count(db, REGULAR, "aal1") == 0
        with db.begin() as connection:
            connection.execute(text("UPDATE public.user_roles SET role='user' WHERE user_id=:uid"), {"uid": REGULAR})
    finally:
        with db.begin() as connection:
            connection.execute(text("DELETE FROM public.projects WHERE id=:id"), {"id": project_id})
            connection.execute(text("DELETE FROM auth.mfa_factors WHERE id=:id"), {"id": factor_id})
            connection.execute(text("UPDATE public.user_roles SET role='user' WHERE user_id IN (:admin,:regular)"), {"admin": ADMIN, "regular": REGULAR})
        db.dispose()


def test_authenticated_cannot_call_private_factor_status_function():
    db = engine()
    try:
        with db.begin() as connection:
            allowed = connection.execute(text("SELECT has_function_privilege('authenticated', 'private.user_has_verified_totp(uuid)', 'EXECUTE')")).scalar_one()
            assert allowed is False
            anon_allowed = connection.execute(text("SELECT has_function_privilege('anon', 'private.user_has_verified_totp(uuid)', 'EXECUTE')")).scalar_one()
            assert anon_allowed is False
    finally:
        db.dispose()


def test_trusted_api_role_can_check_only_the_bound_users_verified_totp():
    db = engine()
    factor_id = uuid4()
    try:
        with db.begin() as connection:
            connection.execute(text("INSERT INTO auth.mfa_factors (id,user_id,factor_type,status) VALUES (:id,:uid,'totp','verified')"), {"id": factor_id, "uid": ADMIN})
        with db.begin() as connection:
            connection.execute(text("SET LOCAL ROLE image_automl_api"))
            connection.execute(text("SELECT set_config('app.verified_user_id', :uid, true)"), {"uid": str(ADMIN)})
            own = connection.execute(text("SELECT private.user_has_verified_totp(:uid)"), {"uid": ADMIN}).scalar_one()
            other = connection.execute(text("SELECT private.user_has_verified_totp(:uid)"), {"uid": REGULAR}).scalar_one()
            assert own is True and other is False
    finally:
        with db.begin() as connection:
            connection.execute(text("DELETE FROM auth.mfa_factors WHERE id=:id"), {"id": factor_id})
        db.dispose()


def test_restrictive_admin_mfa_policy_covers_every_authenticated_data_table():
    db = engine()
    expected = {
        "profiles", "user_roles", "projects", "project_classes", "user_preferences",
        "project_analyses", "processing_jobs", "processing_events", "evaluation_runs",
        "evaluation_class_metrics", "evaluation_benchmarks", "evaluation_confusion",
        "evaluation_recommendations", "model_artifacts", "generated_reports", "predictions",
        "prediction_feedback", "chat_sessions", "chat_messages",
    }
    try:
        with db.begin() as connection:
            rows = connection.execute(text("""
                SELECT tablename, permissive, cmd, qual IS NOT NULL AS has_using,
                       with_check IS NOT NULL AS has_check
                FROM pg_policies
                WHERE schemaname='public' AND policyname LIKE '%_admin_mfa_required'
            """)).mappings().all()
        assert {row["tablename"] for row in rows} == expected
        assert all(row["permissive"] == "RESTRICTIVE" and row["cmd"] == "ALL"
                   and row["has_using"] and row["has_check"] for row in rows)
    finally:
        db.dispose()

