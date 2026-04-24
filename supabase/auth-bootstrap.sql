-- Creates the auth schema stub before GoTrue runs its migrations.
-- auth.uid() is needed by RLS policies in the app migration.
-- The full auth schema (users, sessions, factor_type, etc.) is created by GoTrue.

CREATE SCHEMA IF NOT EXISTS auth;

CREATE OR REPLACE FUNCTION auth.uid()
RETURNS uuid
LANGUAGE sql
STABLE
AS $$
  SELECT COALESCE(
    NULLIF(current_setting('request.jwt.claim.sub', true), ''),
    (NULLIF(current_setting('request.jwt.claims', true), '')::jsonb ->> 'sub')
  )::uuid
$$;
