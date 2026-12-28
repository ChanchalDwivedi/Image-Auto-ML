"""Persistent Gemini quota tests; run only on the disposable SEC-009 database."""
import os
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def db_engine():
    url=os.environ["TEST_DATABASE_ADMIN_URL"]
    parsed=make_url(url)
    assert parsed.host in {"127.0.0.1","localhost"} and parsed.database == "sec009_test"
    return create_engine(url,pool_size=16,max_overflow=0)


def reserve(engine, cap, seconds):
    with engine.begin() as c:
        return c.execute(text("SELECT private.reserve_gemini_global_request(:cap,:seconds)"),
                         {"cap":cap,"seconds":seconds}).scalar_one()


def reset_bucket(engine):
    with engine.begin() as c:
        c.execute(text("DELETE FROM private.gemini_global_usage"))


def test_quota_threshold_shared_across_provider_paths_and_expiration():
    engine=db_engine()
    try:
        reset_bucket(engine)
        # Assistant and analysis both call this same persistent reservation function.
        assert reserve(engine,2,3600) is True
        assert reserve(engine,2,3600) is True
        assert reserve(engine,2,3600) is False
        with engine.begin() as c:
            c.execute(text("UPDATE private.gemini_global_usage SET requested_at=clock_timestamp()-interval '2 seconds'"))
        assert reserve(engine,2,1) is True
    finally: engine.dispose()


def test_quota_atomic_under_concurrent_requests_and_persistent_after_pool_restart():
    engine=db_engine()
    try:
        reset_bucket(engine)
        with ThreadPoolExecutor(max_workers=16) as pool:
            results=list(pool.map(lambda _: reserve(engine,5,3600),range(40)))
        assert results.count(True)==5 and results.count(False)==35
        engine.dispose(); engine=db_engine()
        assert reserve(engine,5,3600) is False
    finally: engine.dispose()


def test_quota_function_is_not_executable_by_authenticated_role():
    engine=db_engine()
    try:
        with engine.begin() as c:
            c.execute(text("SET LOCAL ROLE authenticated"))
            try:
                c.execute(text("SELECT private.reserve_gemini_global_request(1,60)"))
            except Exception:
                return
            assert False,"authenticated role unexpectedly executed quota function"
    finally: engine.dispose()
