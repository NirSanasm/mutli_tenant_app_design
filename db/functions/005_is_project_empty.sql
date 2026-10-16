-- =============================================================================
-- db/functions/005_is_project_empty.sql
--
-- Checks whether a project has no members yet.
-- Used by the `pm_insert` RLS policy to allow the creator of a project
-- to insert themselves as the initial admin without triggering infinite
-- recursion or being blocked by the existing-role requirement.
-- =============================================================================

CREATE OR REPLACE FUNCTION app.is_project_empty(p_project_id uuid)
RETURNS boolean
LANGUAGE sql
SECURITY DEFINER
STABLE
SET search_path = public, pg_temp
AS $$
    SELECT NOT EXISTS (
        SELECT 1
        FROM project_members
        WHERE project_id = p_project_id
    );
$$;

REVOKE ALL ON FUNCTION app.is_project_empty(uuid) FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app.is_project_empty(uuid) TO fastapi_user;
