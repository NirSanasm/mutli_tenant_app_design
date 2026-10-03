-- =============================================================================
-- db/functions/001_has_project_role.sql
--
-- Checks whether the currently authenticated user holds one of the given roles
-- in a specific project (within their tenant).
--
-- Why SECURITY DEFINER?
--   RLS policies on `project_members` cannot directly query `project_members`
--   (that would cause infinite recursion). SECURITY DEFINER bypasses RLS for
--   the function body while still running as the owner (postgres), which is
--   safe because:
--     a) Both user_id AND tenant_id are verified from session GUC variables
--        (not user-supplied parameters), preventing cross-tenant access.
--     b) search_path is pinned to prevent schema injection attacks.
--
-- Called by: projects_select, projects_update, projects_delete,
--            pm_select, pm_insert, pm_update, pm_delete,
--            tasks_select, tasks_insert, tasks_update, tasks_delete policies.
-- =============================================================================

CREATE OR REPLACE FUNCTION app.has_project_role(p_project_id uuid, p_roles text[])
RETURNS boolean
LANGUAGE sql
SECURITY DEFINER
STABLE
SET search_path = public, pg_temp
AS $$
    SELECT EXISTS (
        SELECT 1
        FROM project_members
        WHERE project_id = p_project_id
          AND user_id    = NULLIF(current_setting('app.current_user_id',   true), '')::uuid
          AND tenant_id  = NULLIF(current_setting('app.current_tenant_id', true), '')::uuid
          AND role::text = ANY(p_roles)
    );
$$;

-- Revoke default PUBLIC execute, then grant only to the app runtime user.
REVOKE ALL ON FUNCTION app.has_project_role(uuid, text[]) FROM PUBLIC;
GRANT  EXECUTE ON FUNCTION app.has_project_role(uuid, text[]) TO fastapi_user;
