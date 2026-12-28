"""Add private atomic persistent login throttling state."""
from alembic import op

revision = "20261228_0045"
down_revision = "20261228_0044"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE SCHEMA IF NOT EXISTS private")
    op.execute("REVOKE ALL ON SCHEMA private FROM PUBLIC, anon, authenticated")
    op.execute("GRANT USAGE ON SCHEMA private TO image_automl_api")
    op.execute("""
      CREATE TABLE private.auth_login_limit (
        account_hash char(64) NOT NULL, client_ip inet NOT NULL,
        attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
        window_started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        cooldown_until timestamptz, updated_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        PRIMARY KEY(account_hash, client_ip)
      )
    """)
    op.execute("""CREATE TABLE private.auth_login_ip_limit (
        client_ip inet PRIMARY KEY, attempts integer NOT NULL DEFAULT 0 CHECK (attempts >= 0),
        window_started_at timestamptz NOT NULL DEFAULT clock_timestamp(),
        cooldown_until timestamptz, updated_at timestamptz NOT NULL DEFAULT clock_timestamp())""")
    op.execute("REVOKE ALL ON ALL TABLES IN SCHEMA private FROM PUBLIC, anon, authenticated, image_automl_api")
    op.execute("""
      CREATE FUNCTION private.auth_login_reserve(p_hash char(64), p_ip inet)
      RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
      DECLARE pair_row private.auth_login_limit%ROWTYPE; ip_row private.auth_login_ip_limit%ROWTYPE;
              now_at timestamptz := clock_timestamp(); retry integer;
      BEGIN
        PERFORM pg_advisory_xact_lock(hashtextextended(p_hash::text || '|' || p_ip::text, 91009));
        WITH stale AS (SELECT ctid FROM private.auth_login_limit
          WHERE updated_at < now_at-interval '1 day' LIMIT 100)
        DELETE FROM private.auth_login_limit WHERE ctid IN (SELECT ctid FROM stale);
        DELETE FROM private.auth_login_ip_limit WHERE client_ip=p_ip AND updated_at < now_at-interval '1 day';
        INSERT INTO private.auth_login_limit(account_hash,client_ip) VALUES(p_hash,p_ip)
          ON CONFLICT DO NOTHING;
        SELECT * INTO pair_row FROM private.auth_login_limit WHERE account_hash=p_hash AND client_ip=p_ip FOR UPDATE;
        INSERT INTO private.auth_login_ip_limit(client_ip) VALUES(p_ip) ON CONFLICT DO NOTHING;
        SELECT * INTO ip_row FROM private.auth_login_ip_limit WHERE client_ip=p_ip FOR UPDATE;
        IF pair_row.window_started_at <= now_at - interval '15 minutes' THEN
          UPDATE private.auth_login_limit SET attempts=0, window_started_at=now_at, cooldown_until=NULL
            WHERE account_hash=p_hash AND client_ip=p_ip RETURNING * INTO pair_row;
        END IF;
        IF ip_row.window_started_at <= now_at - interval '15 minutes' THEN
          UPDATE private.auth_login_ip_limit SET attempts=0, window_started_at=now_at, cooldown_until=NULL
            WHERE client_ip=p_ip RETURNING * INTO ip_row;
        END IF;
        IF pair_row.cooldown_until > now_at OR ip_row.cooldown_until > now_at THEN
          retry := greatest(1, ceil(extract(epoch FROM greatest(pair_row.cooldown_until, ip_row.cooldown_until)-now_at))::integer);
          RETURN retry;
        END IF;
        IF pair_row.attempts >= 5 THEN
          UPDATE private.auth_login_limit SET cooldown_until=now_at+interval '15 minutes', updated_at=now_at
            WHERE account_hash=p_hash AND client_ip=p_ip;
          RETURN 900;
        END IF;
        IF ip_row.attempts >= 30 THEN
          UPDATE private.auth_login_ip_limit SET cooldown_until=now_at+interval '15 minutes', updated_at=now_at WHERE client_ip=p_ip;
          RETURN 900;
        END IF;
        UPDATE private.auth_login_limit SET attempts=attempts+1, updated_at=now_at WHERE account_hash=p_hash AND client_ip=p_ip;
        RETURN 0;
      END $$
    """)
    op.execute("""CREATE FUNCTION private.auth_login_failure(p_ip inet) RETURNS integer
      LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
      DECLARE state private.auth_login_ip_limit%ROWTYPE; now_at timestamptz:=clock_timestamp();
      BEGIN
        PERFORM pg_advisory_xact_lock(hashtextextended(p_ip::text, 91010));
        INSERT INTO private.auth_login_ip_limit(client_ip) VALUES(p_ip) ON CONFLICT DO NOTHING;
        SELECT * INTO state FROM private.auth_login_ip_limit WHERE client_ip=p_ip FOR UPDATE;
        IF state.window_started_at <= now_at-interval '15 minutes' THEN
          UPDATE private.auth_login_ip_limit SET attempts=0,window_started_at=now_at,cooldown_until=NULL WHERE client_ip=p_ip RETURNING * INTO state;
        END IF;
        IF state.attempts >= 30 THEN
          UPDATE private.auth_login_ip_limit SET cooldown_until=now_at+interval '15 minutes',updated_at=now_at WHERE client_ip=p_ip;
          RETURN 900;
        END IF;
        UPDATE private.auth_login_ip_limit SET attempts=attempts+1,updated_at=now_at WHERE client_ip=p_ip;
        RETURN 0;
      END $$""")
    op.execute("""CREATE FUNCTION private.auth_login_success(p_hash char(64), p_ip inet)
      RETURNS void LANGUAGE sql SECURITY DEFINER SET search_path='' AS $$
      DELETE FROM private.auth_login_limit WHERE account_hash=p_hash AND client_ip=p_ip $$""")
    op.execute("REVOKE ALL ON FUNCTION private.auth_login_reserve(char,inet), private.auth_login_success(char,inet), private.auth_login_failure(inet) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION private.auth_login_reserve(char,inet), private.auth_login_success(char,inet), private.auth_login_failure(inet) TO image_automl_api")
    op.execute("""CREATE FUNCTION private.auth_login_cleanup() RETURNS integer LANGUAGE plpgsql SECURITY DEFINER SET search_path=''
      AS $$ DECLARE removed integer; BEGIN
        WITH doomed AS (SELECT ctid FROM private.auth_login_limit WHERE updated_at < clock_timestamp()-interval '1 day' LIMIT 1000)
        DELETE FROM private.auth_login_limit WHERE ctid IN (SELECT ctid FROM doomed);
        GET DIAGNOSTICS removed=ROW_COUNT;
        DELETE FROM private.auth_login_ip_limit WHERE updated_at < clock_timestamp()-interval '1 day';
        RETURN removed;
      END $$""")
    op.execute("REVOKE ALL ON FUNCTION private.auth_login_cleanup() FROM PUBLIC, anon, authenticated, image_automl_api")


def downgrade() -> None:
    op.execute("DROP FUNCTION private.auth_login_cleanup()")
    op.execute("DROP FUNCTION private.auth_login_failure(inet)")
    op.execute("DROP FUNCTION private.auth_login_success(char,inet)")
    op.execute("DROP FUNCTION private.auth_login_reserve(char,inet)")
    op.execute("DROP TABLE private.auth_login_ip_limit, private.auth_login_limit")
