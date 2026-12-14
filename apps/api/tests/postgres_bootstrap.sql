-- Disposable Postgres harness only. Real auth.users and auth.uid() come from Supabase.
CREATE ROLE anon NOLOGIN;
CREATE ROLE authenticated NOLOGIN;
CREATE SCHEMA auth;
CREATE TABLE auth.users (
    id uuid PRIMARY KEY,
    raw_user_meta_data jsonb NOT NULL DEFAULT '{}'::jsonb
);
CREATE FUNCTION auth.uid() RETURNS uuid LANGUAGE sql STABLE AS $$
    SELECT NULLIF(current_setting('request.jwt.claim.sub', true), '')::uuid
$$;
GRANT USAGE ON SCHEMA auth TO authenticated;
INSERT INTO auth.users (id, raw_user_meta_data) VALUES
    ('11111111-1111-4111-8111-111111111111', '{"full_name":" First User "}'),
    ('22222222-2222-4222-8222-222222222222', '{"full_name":"Second User"}');
