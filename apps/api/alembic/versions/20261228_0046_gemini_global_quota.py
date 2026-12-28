"""Add atomic global Gemini request quota shared across provider call paths."""
from alembic import op

revision = "20261228_0046"
down_revision = "20261228_0045"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE TABLE private.gemini_global_usage (requested_at timestamptz NOT NULL DEFAULT clock_timestamp())")
    op.execute("GRANT USAGE ON SCHEMA private TO image_automl_api_write")
    op.execute("REVOKE ALL ON private.gemini_global_usage FROM PUBLIC, anon, authenticated, image_automl_api, image_automl_api_write")
    op.execute("""
      CREATE FUNCTION private.reserve_gemini_global_request(p_limit integer, p_window_seconds integer)
      RETURNS boolean LANGUAGE plpgsql SECURITY DEFINER SET search_path='' AS $$
      DECLARE current_count integer;
      BEGIN
        IF p_limit < 1 OR p_window_seconds < 1 THEN RETURN false; END IF;
        PERFORM pg_advisory_xact_lock(120046120046);
        DELETE FROM private.gemini_global_usage
          WHERE requested_at < clock_timestamp() - make_interval(secs => p_window_seconds);
        SELECT count(*) INTO current_count FROM private.gemini_global_usage
          WHERE requested_at >= clock_timestamp() - make_interval(secs => p_window_seconds);
        IF current_count >= p_limit THEN RETURN false; END IF;
        INSERT INTO private.gemini_global_usage DEFAULT VALUES;
        RETURN true;
      END $$
    """)
    op.execute("REVOKE ALL ON FUNCTION private.reserve_gemini_global_request(integer,integer) FROM PUBLIC, anon, authenticated")
    op.execute("GRANT EXECUTE ON FUNCTION private.reserve_gemini_global_request(integer,integer) TO image_automl_api_write")


def downgrade() -> None:
    op.execute("DROP FUNCTION private.reserve_gemini_global_request(integer,integer)")
    op.execute("DROP TABLE private.gemini_global_usage")
