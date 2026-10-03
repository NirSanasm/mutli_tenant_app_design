-- =============================================================================
-- db/schemas/001_create_app_schema.sql
--
-- Creates the private `app` schema used to house SECURITY DEFINER helper
-- functions. These functions are the only safe way for RLS policies to call
-- cross-table logic without causing infinite recursion.
--
-- The `app` schema is intentionally separate from `public` to make it clear
-- that these functions are internal infrastructure, not application tables.
-- =============================================================================

CREATE SCHEMA IF NOT EXISTS app;

-- Grant USAGE so fastapi_user can call functions inside this schema.
-- EXECUTE grants on individual functions are set in each function's SQL file.
GRANT USAGE ON SCHEMA app TO fastapi_user;
