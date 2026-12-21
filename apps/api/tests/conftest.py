"""Shared disposable database fixtures for focused integration tests."""

import os
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


# Tests must not inherit a developer's runtime host allowlist from .env.  The
# application remains strict in normal processes; this only makes Starlette's
# default TestClient host deterministic before the app module is imported.
os.environ["API_ALLOWED_HOSTS"] = "localhost,127.0.0.1,testserver"


def _local_database_url() -> str:
    url = os.getenv("TEST_DATABASE_URL")
    if not url:
        pytest.skip("Set TEST_DATABASE_URL for disposable Postgres integration")
    if make_url(url).host not in {"127.0.0.1", "localhost"}:
        raise RuntimeError("TEST_DATABASE_URL must point to local disposable Postgres")
    return url


@pytest.fixture
def phase02_users_and_projects():
    """Create only this test's users/projects and remove them by cascading owner deletion."""

    url = _local_database_url()
    engine = create_engine(url)
    one, two = uuid4(), uuid4()
    one_project, one_processing, two_project = uuid4(), uuid4(), uuid4()
    with engine.begin() as connection:
        connection.execute(
            text("""
                INSERT INTO auth.users (id, raw_user_meta_data)
                VALUES (:one, CAST(:one_meta AS jsonb)), (:two, CAST(:two_meta AS jsonb))
            """),
            {"one": one, "two": two, "one_meta": '{"full_name":"First User"}',
             "two_meta": '{"full_name":"Second User"}'},
        )
        connection.execute(
            text("""
                INSERT INTO public.projects (id, owner_id, name, status)
                VALUES (:one_project, :one, 'One project', 'draft'),
                       (:one_processing, :one, 'Another project', 'processing'),
                       (:two_project, :two, 'Two project', 'completed')
            """),
            {"one_project": one_project, "one_processing": one_processing,
             "two_project": two_project, "one": one, "two": two},
        )
        connection.execute(
            text("""
                INSERT INTO public.project_classes (project_id, name, description)
                VALUES (:one_project, 'Cat', 'Domestic cat'),
                       (:two_project, 'Dog', 'Domestic dog')
            """),
            {"one_project": one_project, "two_project": two_project},
        )
    try:
        yield {
            "url": url, "one": one, "two": two,
            "one_project": str(one_project), "one_processing": str(one_processing),
            "two_project": str(two_project),
        }
    finally:
        with engine.begin() as connection:
            connection.execute(text("DELETE FROM auth.users WHERE id IN (:one, :two)"),
                               {"one": one, "two": two})
        engine.dispose()
