"""Real PostgreSQL checks. Run only with the harness-created disposable database."""
import os
from concurrent.futures import ThreadPoolExecutor
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url


def engine():
    url = os.environ["TEST_DATABASE_ADMIN_URL"]
    parsed = make_url(url)
    assert parsed.host in {"127.0.0.1", "localhost"}
    assert parsed.database == "sec009_test"
    return create_engine(url, pool_size=12, max_overflow=0)


def reserve(db, account="a" * 64, ip="198.51.100.10"):
    with db.begin() as c:
        return c.execute(text("SELECT private.auth_login_reserve(:a,CAST(:ip AS inet))"), {"a": account, "ip": ip}).scalar_one()


def test_threshold_cooldown_expiry_and_reset():
    db=engine(); account="1"*64; ip="198.51.100.1"
    try:
        with db.begin() as c: c.execute(text("DELETE FROM private.auth_login_limit WHERE account_hash=:a"), {"a":account})
        assert [reserve(db,account,ip) for _ in range(5)] == [0]*5
        assert reserve(db,account,ip) == 900
        with db.begin() as c:
            c.execute(text("UPDATE private.auth_login_limit SET cooldown_until=clock_timestamp()-interval '1 second', window_started_at=clock_timestamp()-interval '16 minutes' WHERE account_hash=:a AND client_ip=CAST(:ip AS inet)"), {"a":account,"ip":ip})
        assert reserve(db,account,ip) == 0
        with db.begin() as c: c.execute(text("SELECT private.auth_login_success(:a,CAST(:ip AS inet))"), {"a":account,"ip":ip})
        assert reserve(db,account,ip) == 0
    finally: db.dispose()


def test_atomic_threshold_across_concurrent_calls():
    db=engine(); account="2"*64; ip="198.51.100.2"
    with db.begin() as c: c.execute(text("DELETE FROM private.auth_login_limit WHERE account_hash=:a"), {"a":account})
    try:
        with ThreadPoolExecutor(max_workers=12) as pool:
            results=list(pool.map(lambda _: reserve(db,account,ip), range(20)))
        assert results.count(0)==5 and results.count(900)==15
    finally: db.dispose()


def test_account_ip_isolation_success_and_restart_persistence():
    db=engine(); account="3"*64
    try:
        with db.begin() as c: c.execute(text("DELETE FROM private.auth_login_limit WHERE account_hash=:a"), {"a":account})
        for _ in range(5): assert reserve(db,account,"198.51.100.3")==0
        assert reserve(db,account,"198.51.100.4")==0
        assert reserve(db,"4"*64,"198.51.100.3")==0
        db.dispose(); db=engine()
        assert reserve(db,account,"198.51.100.3")==900
        with db.begin() as c: c.execute(text("SELECT private.auth_login_success(:a,CAST(:ip AS inet))"), {"a":account,"ip":"198.51.100.3"})
        assert reserve(db,account,"198.51.100.3")==0
    finally: db.dispose()


def test_ip_failure_abuse_limit_and_cleanup():
    db=engine(); ip="198.51.100.5"
    try:
        with db.begin() as c: c.execute(text("DELETE FROM private.auth_login_ip_limit WHERE client_ip=CAST(:ip AS inet)"), {"ip":ip})
        for _ in range(30):
            with db.begin() as c: assert c.execute(text("SELECT private.auth_login_failure(CAST(:ip AS inet))"), {"ip":ip}).scalar_one()==0
        with db.begin() as c: assert c.execute(text("SELECT private.auth_login_failure(CAST(:ip AS inet))"), {"ip":ip}).scalar_one()==900
        with db.begin() as c:
            c.execute(text("UPDATE private.auth_login_limit SET updated_at=clock_timestamp()-interval '2 days'"))
            c.execute(text("SELECT private.auth_login_cleanup()"))
            assert c.execute(text("SELECT count(*) FROM private.auth_login_limit WHERE updated_at<clock_timestamp()-interval '1 day'")).scalar_one()==0
    finally: db.dispose()


def test_private_function_permissions():
    db=engine()
    try:
        with db.begin() as c:
            c.execute(text("SET LOCAL ROLE authenticated"))
            try:
                c.execute(text("SELECT private.auth_login_reserve(:a,CAST(:ip AS inet))"), {"a":"5"*64,"ip":"198.51.100.6"})
            except Exception:
                return
            assert False, "authenticated role unexpectedly executed private limiter function"
    finally: db.dispose()

