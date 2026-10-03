-- =============================================================================
-- db/policies/001_enable_rls.sql
--
-- Enables Row Level Security on all application tables.
-- FORCE ROW LEVEL SECURITY ensures policies apply even to the table owner
-- (the postgres superuser) — critical for local testing to catch policy bugs
-- that would otherwise be hidden because superusers bypass RLS by default.
-- =============================================================================

ALTER TABLE users            ENABLE ROW LEVEL SECURITY;
ALTER TABLE users            FORCE  ROW LEVEL SECURITY;

ALTER TABLE projects         ENABLE ROW LEVEL SECURITY;
ALTER TABLE projects         FORCE  ROW LEVEL SECURITY;

ALTER TABLE project_members  ENABLE ROW LEVEL SECURITY;
ALTER TABLE project_members  FORCE  ROW LEVEL SECURITY;

ALTER TABLE tasks            ENABLE ROW LEVEL SECURITY;
ALTER TABLE tasks            FORCE  ROW LEVEL SECURITY;

ALTER TABLE invitations      ENABLE ROW LEVEL SECURITY;
ALTER TABLE invitations      FORCE  ROW LEVEL SECURITY;
