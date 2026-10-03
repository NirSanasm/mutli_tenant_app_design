-- =============================================================================
-- db/roles/001_create_roles.sql
--
-- Run ONCE by a superuser (postgres) on a fresh database.
-- Creates the restricted runtime user that the FastAPI app connects with.
-- This file is intentionally NOT embedded in Alembic — role creation requires
-- superuser privileges that the app's own DB user does not have.
--
-- Usage:
--   psql -U postgres -d <your_database> -f db/roles/001_create_roles.sql
-- =============================================================================

-- Create the application runtime user (skip if already exists)
DO $$
BEGIN
    IF NOT EXISTS (SELECT FROM pg_catalog.pg_roles WHERE rolname = 'fastapi_user') THEN
        CREATE ROLE fastapi_user WITH LOGIN PASSWORD 'admin';
    END IF;
END
$$;

-- Grant connect rights on the database
GRANT CONNECT ON DATABASE your_db_name TO fastapi_user;

-- Grant usage on the public schema (tables are created here)
GRANT USAGE ON SCHEMA public TO fastapi_user;

-- Grant DML on all current and future tables in public schema
-- NOTE: DDL (CREATE TABLE, ALTER TABLE) is intentionally NOT granted.
-- Alembic migrations must be run as the postgres superuser (via ALEMBIC_DB_URL).
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO fastapi_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO fastapi_user;

-- Grant usage on sequences (for auto-generated PKs)
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO fastapi_user;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
    GRANT USAGE, SELECT ON SEQUENCES TO fastapi_user;
